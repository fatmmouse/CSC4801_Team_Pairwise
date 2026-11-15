"""Run the self-contained local grading environment as one non-root user."""
import os
from pathlib import Path
import signal
import subprocess
import sys

import psycopg
from psycopg import sql


def main():
    data = Path(os.environ.get('PGDATA', '/data/postgres'))
    socket = Path(os.environ.get('DB_HOST', '/data/socket'))
    socket.mkdir(parents=True, exist_ok=True, mode=0o700)
    data.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(data, 0o700)
    if not (data / 'PG_VERSION').exists():
        subprocess.run([
            'initdb', '-D', str(data), '--username=pairwise', '--auth-local=peer',
            '--auth-host=reject', '--encoding=UTF8', '--locale=C.UTF-8',
        ], check=True)
    subprocess.run([
        'pg_ctl', '-D', str(data), '-l', '/data/postgres.log',
        '-o', f"-k {socket} -c listen_addresses='' -c max_connections=30 -c shared_buffers=64MB",
        '-w', 'start',
    ], check=True)
    child = None
    try:
        with psycopg.connect(dbname='postgres', user='pairwise', host=str(socket), autocommit=True) as connection:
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
