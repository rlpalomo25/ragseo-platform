"""Visby report modules: task/content/gap/review tables and wider source_kind.

Revision ID: 0021_visby_modules
Revises: 0020_app_settings
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0021_visby_modules"
down_revision = "0020_app_settings"
branch_labels = None
depends_on = None

EXISTING_VISBY_TABLES = (
    "visby_projects", "visby_prompt_set_versions", "visby_prompts",
    "visby_observations", "visby_brand_mentions", "visby_citations",
    "visby_competitor_benchmarks", "visby_traffic_daily", "visby_metric_dictionary",
)
NEW_TABLES = (
    "visby_tasks", "visby_content", "visby_gap_analysis", "visby_reviews",
)

COMMON = (
    ("id", Uuid(as_uuid=True), {"primary_key": True}),
    ("source_export_id", Uuid(as_uuid=True), {"nullable": False}),
    ("sync_run_id", Uuid(as_uuid=True), {}),
    ("observed_at", sa.DateTime(timezone=True), {"nullable": False, "server_default": sa.func.now()}),
    ("ingested_at", sa.DateTime(timezone=True), {"nullable": False, "server_default": sa.func.now()}),
    ("source_kind", sa.String(40), {"nullable": False}),
    ("methodology_version", sa.String(40), {}),
)
PROVENANCE = (
    ("provenance_source", sa.String(50), {"nullable": False, "server_default": "visby"}),
    ("import_method", sa.String(30), {"nullable": False, "server_default": "file"}),
    ("capture_method", sa.String(30), {"nullable": False, "server_default": "mcp_summary"}),
    ("request_fingerprint", sa.String(64), {}),
    ("data_as_of", sa.DateTime(timezone=True), {}),
    ("is_estimate", sa.Boolean(), {"nullable": False, "server_default": sa.true()}),
    ("signal_family", sa.String(50), {"nullable": False, "server_default": "visby_simulated_visibility"}),
    ("raw_payload", sa.JSON(), {}),
)

SPECS = {
    "visby_tasks": (
        [
            ("project_id", sa.String(100), {"nullable": False}),
            ("task_id", sa.String(100), {"nullable": False}),
            ("title", sa.String(500), {}),
            ("description", sa.String(2000), {}),
            ("status", sa.String(50), {}),
            ("priority", sa.String(50), {}),
            ("priority_rank", sa.Integer(), {}),
            ("impact", sa.String(100), {}),
            ("category", sa.String(100), {}),
            ("page_url", sa.String(1000), {}),
            ("due_at", sa.DateTime(timezone=True), {}),
        ],
        ("project_id", "observed_at", "priority", "priority_rank", "task_id"),
        ("uq_visby_task_export", ("source_export_id", "task_id")),
    ),
    "visby_content": (
        [
            ("project_id", sa.String(100), {"nullable": False}),
            ("content_id", sa.String(100), {"nullable": False}),
            ("title", sa.String(500), {}),
            ("status", sa.String(50), {}),
            ("brief_id", sa.String(100), {}),
            ("url", sa.String(1000), {}),
            ("funnel_stage", sa.String(50), {}),
            ("created_at", sa.DateTime(timezone=True), {}),
            ("updated_at", sa.DateTime(timezone=True), {}),
        ],
        ("project_id", "observed_at", "content_id", "status"),
        ("uq_visby_content_export", ("source_export_id", "content_id")),
    ),
    "visby_gap_analysis": (
        [
            ("project_id", sa.String(100), {"nullable": False}),
            ("gap_id", sa.String(100), {"nullable": False}),
            ("prompt", sa.String(1000), {}),
            ("competitor", sa.String(255), {}),
            ("gap_type", sa.String(100), {}),
            ("opportunity_score", sa.Float(), {}),
            ("funnel_stage", sa.String(50), {}),
            ("recommended_task_id", sa.String(100), {}),
            ("recommended_content_id", sa.String(100), {}),
        ],
        ("project_id", "observed_at", "gap_id"),
        ("uq_visby_gap_export", ("source_export_id", "gap_id")),
    ),
    "visby_reviews": (
        [
            ("project_id", sa.String(100), {"nullable": False}),
            ("review_id", sa.String(100), {"nullable": False}),
            ("platform", sa.String(100), {}),
            ("rating", sa.Float(), {}),
            ("sentiment", sa.String(50), {}),
            ("reviewed_at", sa.DateTime(timezone=True), {}),
            ("source_url", sa.String(1000), {}),
        ],
        ("project_id", "observed_at", "review_id", "platform"),
        ("uq_visby_review_export", ("source_export_id", "review_id")),
    ),
}


def _columns(extra):
    return [sa.Column(name, typ, **kw) for name, typ, kw in [*COMMON, *extra, *PROVENANCE]]


def upgrade() -> None:
    for table in EXISTING_VISBY_TABLES:
        op.alter_column(
            table, "source_kind", existing_type=sa.String(20), type_=sa.String(40),
            existing_nullable=False,
        )
    # Blank "Own Domain" cells stay unknown instead of being coerced to false.
    op.alter_column(
        "visby_citations", "is_own_domain", existing_type=sa.Boolean(),
        existing_nullable=False, nullable=True,
    )
    for table, (extra, indexed, unique) in SPECS.items():
        op.create_table(
            table, *_columns(extra),
            sa.ForeignKeyConstraint(["source_export_id"], ["external_exports.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["sync_run_id"], ["api_sync_runs.id"], ondelete="SET NULL"),
        )
        for column in indexed:
            op.create_index(f"ix_{table}_{column}", table, [column])
        op.create_unique_constraint(unique[0], table, list(unique[1]))


def downgrade() -> None:
    for table in reversed(NEW_TABLES):
        op.drop_table(table)
    op.execute("UPDATE visby_citations SET is_own_domain = false WHERE is_own_domain IS NULL")
    op.alter_column(
        "visby_citations", "is_own_domain", existing_type=sa.Boolean(),
        existing_nullable=True, nullable=False,
    )
    for table in EXISTING_VISBY_TABLES:
        op.alter_column(
            table, "source_kind", existing_type=sa.String(40), type_=sa.String(20),
            existing_nullable=False,
        )
