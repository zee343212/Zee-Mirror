"""Add is_authorized column to users table

Revision ID: a1b2c3d4e5f6
Revises: 6f8a3e2b9c01
Create Date: 2026-06-10 15:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = '6f8a3e2b9c01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    has_column = any(col['name'] == 'is_authorized' for col in inspector.get_columns('users'))
    if not has_column:
        op.add_column('users', sa.Column('is_authorized', sa.Boolean(), nullable=True))
    op.execute("UPDATE users SET is_authorized = 0 WHERE is_authorized IS NULL")


def downgrade() -> None:
    op.drop_column('users', 'is_authorized')
