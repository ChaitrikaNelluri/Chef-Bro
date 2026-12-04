"""Initial schema.

Baseline revision. It creates the schema from SQLAlchemy metadata rather than a hand-written
copy of 25 tables, which keeps column definitions in exactly one place (the models) and makes the
first migration dialect-correct for both PostgreSQL (pgvector) and SQLite. Subsequent revisions
are generated with `alembic revision --autogenerate`.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-01-05
"""

from __future__ import annotations

from alembic import op

from app.core.db import Base
import app.models  # noqa: F401  (populate metadata)

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_knowledge_chunks_embedding_cosine "
            "ON knowledge_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)"
        )


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
