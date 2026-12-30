"""Fresh database per case. Optional PostgreSQL lives in a private temporary directory."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from meetingos.storage import initialize, local_engine


def pytest_addoption(parser):
    parser.addoption(
        "--pg-bin", help="Run against a disposable PostgreSQL cluster from this bin folder"
    )


@pytest.fixture(scope="session")
def postgres(request):
    option = request.config.getoption("--pg-bin")
    if not option:
        yield None
        return
    binaries = Path(option).resolve(strict=True)
    env = {"PATH": os.defpath, "LC_ALL": "C"}
    # Short path for the Unix socket. No TCP listener, inherited database URL or shared data.
    with TemporaryDirectory(prefix="mos-pg-", dir="/tmp") as private:
        data = Path(private) / "cluster"
        subprocess.run(
            [
                binaries / "initdb",
                "-D",
                data,
                "-U",
                "tester",
                "-A",
                "trust",
                "--encoding=UTF8",
                "--no-locale",
            ],
            env=env,
            check=True,
        )
        control = [binaries / "pg_ctl", "-D", data, "-w"]
        options = f"-c listen_addresses='' -k {private} -c unix_socket_permissions=0700"
        subprocess.run(
            [*control, "-l", Path(private) / "server.log", "-o", options, "start"],
            check=True,
            env=env,
        )
        try:
            yield URL.create(
                "postgresql+psycopg",
                username="tester",
                database="postgres",
                query={"host": private},
            )
        finally:
            subprocess.run([*control, "-m", "fast", "stop"], env=env, check=True)


@pytest.fixture
def engine(tmp_path, postgres):
    if postgres is None:
        db = local_engine(tmp_path / "crm.sqlite3")
    else:
        schema = "test_" + uuid4().hex
        admin = create_engine(postgres)
        with admin.begin() as conn:
            conn.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
        admin.dispose()
        db = create_engine(postgres, connect_args={"options": f"-c search_path={schema}"})
    try:
        initialize(db)
        yield db
    finally:
        db.dispose()
