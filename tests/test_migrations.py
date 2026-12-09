from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

ROOT = Path(__file__).resolve().parents[1]


def test_alembic_configuration_points_to_migrations():
    config = Config(str(ROOT / "alembic.ini"))
    assert config.get_main_option("script_location") == "backend/database/migrations"


def test_latest_schema_is_the_single_head_revision():
    config = Config(str(ROOT / "alembic.ini"))
    scripts = ScriptDirectory.from_config(config)
    assert scripts.get_current_head() == "0005_cleanup_workspace"
    expected = [
        ("0001_initial_schema", None),
        ("0002_document_ownership", "0001_initial_schema"),
        ("0003_message_citations", "0002_document_ownership"),
        ("0004_workspaces", "0003_message_citations"),
    ]
    for revision, parent in expected:
        item = scripts.get_revision(revision)
        assert item is not None
        assert item.down_revision == parent


def test_postgres_schema_is_not_created_by_runtime_bootstrap():
    source = (ROOT / "backend" / "database" / "database.py").read_text(encoding="utf-8")
    assert "if self.is_postgres:" in source
    assert "PostgreSQL schema lifecycle is owned by Alembic migrations." in source
