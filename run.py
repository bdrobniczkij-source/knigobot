"""Подготовить базу и запустить сайт одной командой."""
import sys

import uvicorn
from alembic import command
from alembic.config import Config

from app.database import ROOT
from app.services.security import initialize_key


def prepare() -> None:
    initialize_key()
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")


if __name__ == "__main__":
    prepare()
    if "--prepare-only" not in sys.argv:
        print("Откройте http://127.0.0.1:8000", flush=True)
        uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
