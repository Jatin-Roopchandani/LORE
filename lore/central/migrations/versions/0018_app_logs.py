"""Application logs table for the Settings Logs tab.

Revision ID: 0018
Revises: 0017
"""
import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "app_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("level", sa.String(16), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("source", sa.String(64), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("detail", sa.JSON()),
        sa.Column("user_id", sa.String(64)),
        sa.Column("request_id", sa.String(36)),
        sa.CheckConstraint("level IN ('info', 'warning', 'error')",
                           name="ck_app_logs_level"),
        sa.CheckConstraint("category IN ('api', 'epub', 'auth', 'system')",
                           name="ck_app_logs_category"),
    )
    op.create_index("ix_app_logs_created", "app_logs", ["created_at"])
    op.create_index("ix_app_logs_user_created", "app_logs", ["user_id", "created_at"])
    op.create_index("ix_app_logs_category_level", "app_logs", ["category", "level"])


def downgrade() -> None:
    op.drop_index("ix_app_logs_category_level", table_name="app_logs")
    op.drop_index("ix_app_logs_user_created", table_name="app_logs")
    op.drop_index("ix_app_logs_created", table_name="app_logs")
    op.drop_table("app_logs")
