"""The full-refresh must never target a non-project database."""
import pytest
from sqlalchemy import create_engine
from pipeline.load import load_warehouse

def test_non_project_database_rejected_before_connection():
    engine = create_engine("postgresql+psycopg2://placeholder:placeholder@localhost/other_database")
    with pytest.raises(ValueError, match="dedicated PostgreSQL"):
        load_warehouse(engine, {}, [])
    engine.dispose()
