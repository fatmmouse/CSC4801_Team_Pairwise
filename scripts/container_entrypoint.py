"""Run the self-contained local grading environment as one non-root user."""
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys

import psycopg
from psycopg import sql


def database_port(environ=os.environ):
    """Return the DB_PORT shared by the bundled server and every client."""
    raw = environ.get('DB_PORT', '5432').strip() or '5432'
    try:
        port = int(raw)
    except ValueError:
        port = 0
    if not 1 <= port <= 65535:
        raise SystemExit(f'DB_PORT must be an integer between 1 and 65535, got {raw!r}')
    return port


def server_start_command(data, socket, port):
    """Build the pg_ctl start command.

    pg_ctl hands the -o string to /bin/sh, so the socket directory is shell-quoted
    to stay one argument even when it contains spaces (#33). The port is passed
    explicitly so the server listens where Django's DB_PORT points (#32).
    """
    options = ' '.join([
        '-k', shlex.quote(str(socket)),
        '-p', str(port),
        '-c', "listen_addresses=''",
        '-c', 'max_connections=30',
        '-c', 'shared_buffers=64MB',
    ])
    return ['pg_ctl', '-D', str(data), '-l', '/data/postgres.log', '-o', options, '-w', 'start']


def main():
    data = Path(os.environ.get('PGDATA', '/data/postgres'))
    socket = Path(os.environ.get('DB_HOST', '/data/socket'))
    port = database_port()
    socket.mkdir(parents=True, exist_ok=True, mode=0o700)
    data.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(data, 0o700)
    if not (data / 'PG_VERSION').exists():
        subprocess.run([
            'initdb', '-D', str(data), '--username=pairwise', '--auth-local=peer',
            '--auth-host=reject', '--encoding=UTF8', '--locale=C.UTF-8',
        ], check=True)
    subprocess.run(server_start_command(data, socket, port), check=True)
    child = None
    try:
        with psycopg.connect(dbname='postgres', user='pairwise', host=str(socket), port=port, autocommit=True) as connection:
            name = os.environ.get('DB_NAME', 'recruit')
            if connection.execute('SELECT 1 FROM pg_database WHERE datname = %s', [name]).fetchone() is None:
                connection.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        subprocess.run([sys.executable, 'manage.py', 'migrate', '--noinput'], check=True)
        if len(sys.argv) > 1:
            command = sys.argv[1:]
        else:
            command = ['gunicorn', 'config.wsgi:application', '--bind', '0.0.0.0:8080', '--workers', '2', '--timeout', '30', '--access-logfile', '-']
        child = subprocess.Popen(command)

        def terminate(signum, frame):
            if child.poll() is None:
                child.send_signal(signum)

        signal.signal(signal.SIGTERM, terminate)
        signal.signal(signal.SIGINT, terminate)
        return child.wait()
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            child.wait(timeout=20)
        subprocess.run(['pg_ctl', '-D', str(data), '-m', 'fast', '-w', 'stop'], check=False)


if __name__ == '__main__':
    raise SystemExit(main())
