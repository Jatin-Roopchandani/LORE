"""Sign-in with a generic OpenID Connect provider: identities may be 'oidc'

The check on `identities.provider` listed google, github and email; an
identity from the generic OIDC provider (lore.auth.providers.OIDCProvider) is
stored as 'oidc'. Going back removes those identities (their users stay).

Revision ID: 0018
Revises: 0017
"""
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

_OLD = "provider IN ('google', 'github', 'email')"
_NEW = "provider IN ('google', 'github', 'email', 'oidc')"


def upgrade() -> None:
    _providers(_NEW)


def downgrade() -> None:
    op.execute("DELETE FROM identities WHERE provider = 'oidc'")
    _providers(_OLD)


def _providers(allowed: str) -> None:
    # SQLite rebuilds the table (batch mode); Postgres alters it in place.
    with op.batch_alter_table("identities") as batch:
        batch.drop_constraint("ck_identities_provider", type_="check")
        batch.create_check_constraint("ck_identities_provider", allowed)
