"""Visby snapshot tables and read-only visibility fusion view.

Revision ID: 0019_visby_snapshots
Revises: 0018_ubersuggest_estimates
Create Date: 2026-11-26
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Uuid

revision = "0019_visby_snapshots"
down_revision = "0018_ubersuggest_estimates"
branch_labels = None
depends_on = None

COMMON = (
    ("id", Uuid(as_uuid=True), {"primary_key": True}),
    ("source_export_id", Uuid(as_uuid=True), {"nullable": False}),
    ("sync_run_id", Uuid(as_uuid=True), {}),
    ("observed_at", sa.DateTime(timezone=True), {"nullable": False, "server_default": sa.func.now()}),
    ("ingested_at", sa.DateTime(timezone=True), {"nullable": False, "server_default": sa.func.now()}),
    ("source_kind", sa.String(20), {"nullable": False}),
    ("methodology_version", sa.String(40), {}),
)

PROVENANCE = (
    ("provenance_source", sa.String(50), {"nullable": False, "server_default": "visby"}),
    ("import_method", sa.String(30), {"nullable": False, "server_default": "api"}),
    ("capture_method", sa.String(30), {"nullable": False, "server_default": "mcp_summary"}),
    ("request_fingerprint", sa.String(64), {}),
    ("data_as_of", sa.DateTime(timezone=True), {}),
    ("is_estimate", sa.Boolean(), {"nullable": False, "server_default": sa.true()}),
    ("signal_family", sa.String(50), {"nullable": False, "server_default": "visby_simulated_visibility"}),
    ("raw_payload", sa.JSON(), {}),
)


def _cols(extra):
    return [sa.Column(n, t, **kw) for n, t, kw in [*COMMON, *extra, *PROVENANCE]]


def upgrade() -> None:
    specs = {
        "visby_projects": [
            ("workspace_id", sa.String(100), {"nullable": False}),
            ("project_id", sa.String(100), {"nullable": False}),
            ("domain", sa.String(255), {"nullable": False}),
            ("brand", sa.String(255), {}),
            ("engines", sa.JSON(), {}),
            ("engine_set_version", sa.String(64), {}),
            ("language", sa.String(20), {}),
            ("location", sa.String(50), {}),
        ],
        "visby_prompt_set_versions": [
            ("project_id", sa.String(100), {"nullable": False}),
            ("version", sa.String(64), {"nullable": False}),
            ("activated_at", sa.DateTime(timezone=True), {}),
            ("checksum", sa.String(64), {}),
            ("archived_prompt_count", sa.Integer(), {"nullable": False, "server_default": "0"}),
        ],
        "visby_prompts": [
            ("project_id", sa.String(100), {"nullable": False}),
            ("prompt_id", sa.String(100), {"nullable": False}),
            ("text", sa.String(1000), {"nullable": False}),
            ("funnel_stage", sa.String(50), {}),
            ("tags", sa.JSON(), {}),
            ("is_branded", sa.Boolean(), {"nullable": False, "server_default": sa.false()}),
            ("language", sa.String(20), {}),
            ("location", sa.String(50), {}),
            ("prompt_set_version", sa.String(64), {}),
            ("first_seen_at", sa.DateTime(timezone=True), {}),
            ("archived_at", sa.DateTime(timezone=True), {}),
        ],
        "visby_observations": [
            ("project_id", sa.String(100), {"nullable": False}),
            ("prompt_id", sa.String(100), {"nullable": False}),
            ("engine", sa.String(50), {"nullable": False}),
            ("run_index", sa.Integer(), {"nullable": False, "server_default": "1"}),
            ("visibility_score", sa.Float(), {}),
            ("mentioned", sa.Boolean(), {}),
            ("mention_count", sa.Integer(), {}),
            ("position", sa.Float(), {}),
            ("sentiment", sa.String(50), {}),
            ("intent", sa.String(50), {}),
            ("answers_analyzed", sa.Integer(), {}),
            ("answer_text_hash", sa.String(64), {}),
            ("model_version_hint", sa.String(100), {}),
            ("prompt_set_version", sa.String(64), {}),
            ("competitor_set_version", sa.String(64), {}),
        ],
        "visby_brand_mentions": [
            ("observation_id", Uuid(as_uuid=True), {"nullable": False}),
            ("brand_name", sa.String(255), {"nullable": False}),
            ("is_own_brand", sa.Boolean(), {"nullable": False, "server_default": sa.false()}),
            ("mention_position", sa.Integer(), {}),
            ("sentiment", sa.String(50), {}),
        ],
        "visby_citations": [
            ("observation_id", Uuid(as_uuid=True), {"nullable": False}),
            ("cited_url", sa.String(1000), {"nullable": False}),
            ("cited_domain", sa.String(255), {}),
            ("is_own_domain", sa.Boolean(), {"nullable": False, "server_default": sa.false()}),
            ("citation_position", sa.Integer(), {}),
            ("source_title", sa.String(500), {}),
        ],
        "visby_competitor_benchmarks": [
            ("project_id", sa.String(100), {"nullable": False}),
            ("engine", sa.String(50), {"nullable": False}),
            ("funnel_stage", sa.String(50), {}),
            ("competitor_id", sa.String(100), {"nullable": False}),
            ("share_of_voice", sa.Float(), {}),
            ("mention_rate", sa.Float(), {}),
            ("avg_position", sa.Float(), {}),
            ("visibility_score", sa.Float(), {}),
            ("competitor_set_version", sa.String(64), {}),
        ],
        "visby_traffic_daily": [
            ("project_id", sa.String(100), {"nullable": False}),
            ("domain", sa.String(255), {"nullable": False}),
            ("source_engine", sa.String(50), {"nullable": False}),
            ("day", sa.Date(), {"nullable": False}),
            ("sessions", sa.Integer(), {}),
            ("page_views", sa.Integer(), {}),
            ("conversions", sa.Integer(), {}),
            ("revenue", sa.Float(), {}),
            ("engagement_seconds", sa.Float(), {}),
        ],
        "visby_metric_dictionary": [
            ("metric_code", sa.String(100), {"nullable": False}),
            ("source", sa.String(50), {"nullable": False}),
            ("unit", sa.String(50), {}),
            ("grain", sa.String(50), {}),
            ("denominator", sa.String(100), {}),
            ("collection_method", sa.String(50), {}),
            ("caveat", sa.String(500), {}),
        ],
    }
    for table, extra in specs.items():
        op.create_table(
            table, *_cols(extra),
            sa.ForeignKeyConstraint(["source_export_id"], ["external_exports.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["sync_run_id"], ["api_sync_runs.id"], ondelete="SET NULL"),
        )
        op.create_index(f"ix_{table}_observed_at", table, ["observed_at"])
        op.create_index(f"ix_{table}_request_fingerprint", table, ["request_fingerprint"])

    op.create_unique_constraint(
        "uq_visby_observation", "visby_observations",
        ["source_export_id", "project_id", "prompt_id", "engine", "observed_at", "run_index"],
    )
    op.create_unique_constraint(
        "uq_visby_traffic_day", "visby_traffic_daily",
        ["source_export_id", "domain", "source_engine", "day"],
    )
    op.execute(
        """
        CREATE VIEW visibility_fusion_daily AS
        SELECT
            p.domain,
            o.observed_at::date AS day,
            o.engine,
            o.prompt_id AS key,
            o.visibility_score AS visby_visibility_score,
            o.answers_analyzed AS sample_size,
            o.methodology_version,
            o.provenance_source AS source_export_provenance
        FROM visby_observations o
        JOIN visby_projects p ON p.project_id = o.project_id

        UNION ALL

        SELECT
            m.source_ref AS domain,
            m.data_as_of::date AS day,
            'gsc_observed' AS engine,
            m.subject AS key,
            NULL::float AS visby_visibility_score,
            NULL::int AS sample_size,
            NULL::varchar AS methodology_version,
            m.source AS source_export_provenance
        FROM metric_observations m
        WHERE m.signal_family = 'measured' AND m.source = 'gsc'
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS visibility_fusion_daily")
    for table in (
        "visby_metric_dictionary", "visby_traffic_daily", "visby_competitor_benchmarks",
        "visby_citations", "visby_brand_mentions", "visby_observations",
        "visby_prompts", "visby_prompt_set_versions", "visby_projects",
    ):
        op.drop_table(table)
