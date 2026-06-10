"""Expand Task model with full fields (ALTER TABLE, preserves data)

Revision ID: 6f8a3e2b9c01
Revises: 34d9c1e2a617
Create Date: 2026-06-10 14:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = '6f8a3e2b9c01'
down_revision: Union[str, Sequence[str], None] = '34d9c1e2a617'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('tasks', sa.Column('task_id', sa.String(), nullable=True))
    op.add_column('tasks', sa.Column('chat_id', sa.BigInteger(), nullable=True))
    op.add_column('tasks', sa.Column('message_id', sa.BigInteger(), nullable=True))
    op.add_column('tasks', sa.Column('url', sa.Text(), nullable=True))
    op.add_column('tasks', sa.Column('progress_text', sa.Text(), nullable=True))
    op.add_column('tasks', sa.Column('is_aria2', sa.Boolean(), nullable=True))
    op.add_column('tasks', sa.Column('progress', sa.String(), nullable=True))
    op.add_column('tasks', sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True))

    op.alter_column('tasks', 'file_name', new_column_name='name', existing_type=sa.String())

    op.execute("UPDATE tasks SET task_id = COALESCE(gid, CAST(id AS TEXT)) WHERE task_id IS NULL")
    op.execute("UPDATE tasks SET url = '' WHERE url IS NULL")
    op.execute("UPDATE tasks SET chat_id = 0 WHERE chat_id IS NULL")
    op.execute("UPDATE tasks SET message_id = 0 WHERE message_id IS NULL")
    op.execute("UPDATE tasks SET progress = '0%' WHERE progress IS NULL")

    op.create_index(op.f('ix_tasks_task_id'), 'tasks', ['task_id'], unique=True)
    op.create_index(op.f('ix_tasks_user_id'), 'tasks', ['user_id'], unique=False)
    op.create_index(op.f('ix_tasks_gid'), 'tasks', ['gid'], unique=False)


def downgrade() -> None:
    op.drop_table('tasks')
    op.create_table('tasks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('gid', sa.String(), nullable=True),
        sa.Column('status', sa.String(), nullable=True),
        sa.Column('file_name', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_tasks_gid'), 'tasks', ['gid'], unique=False)
    op.create_index(op.f('ix_tasks_id'), 'tasks', ['id'], unique=False)
    op.create_index(op.f('ix_tasks_user_id'), 'tasks', ['user_id'], unique=False)
