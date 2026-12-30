"""Local configuration, migrations and atomic fixture import."""

import json
import os
import re
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, create_engine, event, select
from sqlalchemy.engine import URL

from . import DATA, ROOT
from . import schema_v1 as db
from .domain import Dataset, Meeting


def local_engine(path: Path | None = None) -> Engine:
    if path is None:
        name = os.getenv("MEETINGOS_WORKSPACE", "demo")
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", name):
            raise ValueError("Use a short workspace name with letters, digits, _ or -.")
        path = ROOT / ".local" / f"{name}.sqlite3"
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(path)), connect_args={"timeout": 10})

    @event.listens_for(engine, "connect")
    def configure(connection, _):
        connection.isolation_level = None
        connection.execute("PRAGMA foreign_keys=ON")

    @event.listens_for(engine, "begin")
    def serialize(connection):
        # Reserve the single SQLite writer before reading state, including on retries.
        connection.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


def initialize(engine: Engine) -> None:
    config = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as conn:
        config.attributes["connection"] = conn
        command.upgrade(config, "head")
        seed_if_empty(conn)


def seed_if_empty(conn: Connection) -> None:
    """Load the same synthetic inputs into a new workspace or a disposable lesson."""
    if conn.scalar(select(db.accounts.c.id).limit(1)):
        return  # Never replace a user's simulated updates with a fresh import.
    crm = Dataset.model_validate_json((DATA / "crm.json").read_text())
    for key, table in (
        ("accounts", db.accounts),
        ("contacts", db.contacts),
        ("opportunities", db.opportunities),
        ("tasks", db.tasks),
        ("metadata", db.metadata),
    ):
        conn.execute(table.insert(), [r.model_dump(mode="json") for r in getattr(crm, key)])
    meetings = json.loads((DATA / "meetings.json").read_text())
    conn.execute(
        db.meetings.insert(),
        [Meeting.model_validate_json(json.dumps(m)).model_dump(mode="json") for m in meetings],
    )
