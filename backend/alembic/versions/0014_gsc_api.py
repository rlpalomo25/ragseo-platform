"""Google Search Console API registry and request provenance.

Revision ID: 0014_gsc_api
Revises: 0013_source_foundations
Create Date: 2026-11-26
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0014_gsc_api"
down_revision = "0013_source_foundations"
branch_labels = None
depends_on = None

DETAIL_TABLES = ("search_console_dims", "search_console_daily")


def _add_detail_columns(table: str) -> None:
    op.add_column(
        table,
        sa.Column(
            "property_id",
            Uuid(as_uuid=True),
            sa.ForeignKey("gsc_properties.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(table, sa.Column("property_ref", sa.String(500), nullable=True))
    op.add_column(table, sa.Column("search_type", sa.String(30), nullable=False, server_default="web"))
    op.add_column(table, sa.Column("aggregation_type", sa.String(30), nullable=False, server_default="auto"))
    op.add_column(table, sa.Column("data_state", sa.String(20), nullable=False, server_default="final"))
    op.add_column(table, sa.Column("is_provisional", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column(table, sa.Column("dimension_keys", sa.JSON(), nullable=True))
    op.add_column(table, sa.Column("first_incomplete_date", sa.Date(), nullable=True))
    op.create_index(f"ix_{table}_property_id", table, ["property_id"])
    op.create_index(f"ix_{table}_property_ref", table, ["property_ref"])


def _drop_detail_columns(table: str) -> None:
    op.drop_index(f"ix_{table}_property_ref", table_name=table)
    op.drop_index(f"ix_{table}_property_id", table_name=table)
    for column in (
        "first_incomplete_date",
        "dimension_keys",
        "is_provisional",
        "data_state",
        "aggregation_type",
        "search_type",
        "property_ref",
        "property_id",
    ):
        op.drop_column(table, column)


def upgrade() -> None:
    op.create_table(
        "gsc_properties",
        sa.Column("id", Uuid(as_uuid=True), primary_key=True),
        sa.Column("site_url", sa.String(500), nullable=False),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("credential_ref", sa.String(255), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_canonical", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_finalized_day", sa.Date(), nullable=True),
        sa.Column("last_provisional_day", sa.Date(), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(2000), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("site_url", name="uq_gsc_property_site_url"),
    )
    op.create_index("ix_gsc_properties_site_url", "gsc_properties", ["site_url"], unique=True)
    op.create_index("ix_gsc_properties_domain", "gsc_properties", ["domain"])

    for table in DETAIL_TABLES:
        _add_detail_columns(table)


def downgrade() -> None:
    for table in reversed(DETAIL_TABLES):
        _drop_detail_columns(table)
    op.drop_index("ix_gsc_properties_domain", table_name="gsc_properties")
    op.drop_index("ix_gsc_properties_site_url", table_name="gsc_properties")
    op.drop_table("gsc_properties")
