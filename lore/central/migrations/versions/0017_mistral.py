"""Mistral AI provider: widen api_keys.provider check constraint.

Revision ID: 0017
Revises: 0016
"""
import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

_COLUMNS = (
    "user_id", "provider", "ciphertext", "nonce", "key_version", "last4",
    "added_at", "last_ok_at", "last_error", "model", "fast_model", "models",
    "paid_tier",
)


def _sqlite_rebuild(providers: str, where: str = "") -> None:
    op.create_table(
        "api_keys_new",
        sa.Column("user_id", sa.String(64),
                  sa.ForeignKey("users.id", ondelete="CASCADE"),
                  primary_key=True, nullable=False),
        sa.Column("provider", sa.String(16), primary_key=True, nullable=False),
        sa.Column("ciphertext", sa.LargeBinary, nullable=False),
        sa.Column("nonce", sa.LargeBinary, nullable=False),
        sa.Column("key_version", sa.String(16), nullable=False),
        sa.Column("last4", sa.String(4), nullable=False),
        sa.Column("added_at", sa.DateTime(), nullable=False),
        sa.Column("last_ok_at", sa.DateTime()),
        sa.Column("last_error", sa.String(32)),
        sa.Column("model", sa.String(64)),
        sa.Column("fast_model", sa.String(64)),
        sa.Column("models", sa.JSON),
        sa.Column("paid_tier", sa.Boolean, nullable=False,
                  server_default=sa.false()),
        sa.CheckConstraint(f"provider IN ({providers})",
                           name="ck_api_keys_provider"),
    )
    cols = ", ".join(_COLUMNS)
    op.execute(f"INSERT INTO api_keys_new ({cols}) SELECT {cols} FROM api_keys{where}")
    op.drop_table("api_keys")
    op.rename_table("api_keys_new", "api_keys")


def upgrade() -> None:
    providers = "'gemini', 'anthropic', 'openai', 'mistral'"
    if op.get_bind().dialect.name == "sqlite":
        _sqlite_rebuild(providers)
    else:
        op.drop_constraint("ck_api_keys_provider", "api_keys", type_="check")
        op.create_check_constraint("ck_api_keys_provider", "api_keys",
                                   f"provider IN ({providers})")


def downgrade() -> None:
    providers = "'gemini', 'anthropic', 'openai'"
    if op.get_bind().dialect.name == "sqlite":
        _sqlite_rebuild(providers, where=" WHERE provider != 'mistral'")
    else:
        op.execute("DELETE FROM api_keys WHERE provider = 'mistral'")
        op.drop_constraint("ck_api_keys_provider", "api_keys", type_="check")
        op.create_check_constraint("ck_api_keys_provider", "api_keys",
                                   f"provider IN ({providers})")
