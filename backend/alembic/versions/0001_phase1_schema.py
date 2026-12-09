"""Phase 1 normalized relational schema

Revision ID: 0001_phase1
Revises:
Create Date: 2026-12-09
"""
from alembic import op
from app.database import Base
import app.models  # noqa: F401

revision = "0001_phase1"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
