"""Rehearse with disposable synthetic data, independent of the saved workspace."""

from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from .api import create_app
from .storage import local_engine


def main() -> None:
    with TemporaryDirectory(prefix="meetingos-rehearsal-") as root:
        engine = local_engine(Path(root) / "practice.sqlite3")
        try:
            uvicorn.run(create_app(engine), host="127.0.0.1", port=8024, access_log=False)
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
