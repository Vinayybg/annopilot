from pathlib import Path

from alembic import command
from alembic.config import Config

from app.config import get_settings

API_DIR = Path(__file__).resolve().parents[1]


def test_migrations_apply_and_match_models(tmp_path, monkeypatch):
    """The Alembic history must create exactly the tables the models describe."""
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'm.db'}")
    get_settings.cache_clear()
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "migrations"))
    try:
        command.upgrade(cfg, "head")
        command.check(cfg)  # raises if the models differ from the migrations
        command.downgrade(cfg, "base")
    finally:
        get_settings.cache_clear()
