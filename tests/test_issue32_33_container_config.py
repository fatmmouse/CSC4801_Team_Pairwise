"""Regression tests for #32 (DB_PORT override) and #33 (socket dir with spaces).

The container entrypoint is exercised without Docker: subprocess and psycopg are
replaced so the tests check exactly what would be handed to pg_ctl / postgres.
"""
import importlib.util
from pathlib import Path
import shlex
import sys
from types import SimpleNamespace

import pytest

ENTRYPOINT = Path(__file__).resolve().parent.parent / 'scripts' / 'container_entrypoint.py'


@pytest.fixture
def entrypoint():
    spec = importlib.util.spec_from_file_location('container_entrypoint_under_test', ENTRYPOINT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def postgres_argv(command):
    """pg_ctl runs `postgres <-o options>` through /bin/sh; mimic that word splitting."""
    return shlex.split(command[command.index('-o') + 1])


def option_value(argv, flag):
    return argv[argv.index(flag) + 1]


@pytest.mark.parametrize('socket', ['/data/socket', '/data/review socket', '/data/interview slots', "/data/it's here"])
def test_socket_directory_stays_one_postgres_argument(entrypoint, socket):
    argv = postgres_argv(entrypoint.server_start_command(Path('/data/postgres'), Path(socket), 5432))
    assert option_value(argv, '-k') == socket
    assert argv == ['-k', socket, '-p', '5432', '-c', 'listen_addresses=', '-c', 'max_connections=30', '-c', 'shared_buffers=64MB']


@pytest.mark.parametrize('port', [5432, 5433, 5434])
def test_server_listens_on_configured_port(entrypoint, port):
    argv = postgres_argv(entrypoint.server_start_command(Path('/data/postgres'), Path('/data/socket'), port))
    assert option_value(argv, '-p') == str(port)


@pytest.mark.parametrize(('environ', 'expected'), [({}, 5432), ({'DB_PORT': '5433'}, 5433), ({'DB_PORT': ' 5434 '}, 5434), ({'DB_PORT': ''}, 5432)])
def test_database_port_parsing(entrypoint, environ, expected):
    assert entrypoint.database_port(environ) == expected


@pytest.mark.parametrize('raw', ['abc', '0', '70000', '-1'])
def test_invalid_database_port_fails_with_clear_message(entrypoint, raw):
    with pytest.raises(SystemExit, match='DB_PORT'):
        entrypoint.database_port({'DB_PORT': raw})


def test_main_uses_same_port_and_socket_for_server_and_clients(entrypoint, tmp_path, monkeypatch):
    socket = tmp_path / 'review socket'
    data = tmp_path / 'pg'
    data.mkdir()
    (data / 'PG_VERSION').write_text('15')
    monkeypatch.setenv('PGDATA', str(data))
    monkeypatch.setenv('DB_HOST', str(socket))
    monkeypatch.setenv('DB_PORT', '5433')
    monkeypatch.setattr(sys, 'argv', ['container_entrypoint.py', 'true'])

    runs, connects = [], []
    monkeypatch.setattr(entrypoint.subprocess, 'run', lambda cmd, check=False: runs.append(cmd))

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def execute(self, *args):
            return SimpleNamespace(fetchone=lambda: (1,))

    def fake_connect(**kwargs):
        connects.append(kwargs)
        return FakeConnection()

    monkeypatch.setattr(entrypoint.psycopg, 'connect', fake_connect)
    monkeypatch.setattr(entrypoint.subprocess, 'Popen', lambda cmd: SimpleNamespace(wait=lambda: 0, poll=lambda: 0))
    monkeypatch.setattr(entrypoint.signal, 'signal', lambda *args: None)

    assert entrypoint.main() == 0
    assert socket.is_dir()
    start = next(cmd for cmd in runs if cmd[0] == 'pg_ctl' and 'start' in cmd)
    argv = postgres_argv(start)
    assert option_value(argv, '-k') == str(socket)
    assert option_value(argv, '-p') == '5433'
    assert connects == [{'dbname': 'postgres', 'user': 'pairwise', 'host': str(socket), 'port': 5433, 'autocommit': True}]
