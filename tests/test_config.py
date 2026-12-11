import importlib

import app.config as cfg_mod


def test_postgres_url_normalized_to_psycopg2(monkeypatch):
    for raw in (
        "postgres://user:pass@dpg-host:5432/codexing",
        "postgresql://user:pass@dpg-host:5432/codexing",
    ):
        monkeypatch.setenv("DATABASE_URL", raw)
        importlib.reload(cfg_mod)
        assert cfg_mod.BaseConfig.SQLALCHEMY_DATABASE_URI == "postgresql+psycopg2://user:pass@dpg-host:5432/codexing"

    monkeypatch.delenv("DATABASE_URL", raising=False)
    importlib.reload(cfg_mod)
