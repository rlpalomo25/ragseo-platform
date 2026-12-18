"""Widen router_decisions buyer_state/evaluation_state to TEXT.

The Doc 306 schema accepts unbounded prose for these fields and the LLM
writes sentences; the original varchar(64) columns rejected real model
output at insert time and failed whole analysis runs
(StringDataRightTruncation, live 2026-12-17).

Revision ID: 0036_router_decision_text_states
Revises: 0035_serper_query_intelligence
"""

import sqlalchemy as sa
from alembic import op

revision = "0036_router_decision_text_states"
down_revision = "0035_serper_query_intelligence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("router_decisions", "buyer_state", type_=sa.Text(), existing_nullable=False)
    op.alter_column("router_decisions", "evaluation_state", type_=sa.Text(), existing_nullable=False)


def downgrade() -> None:
    op.alter_column("router_decisions", "buyer_state", type_=sa.String(64), existing_nullable=False)
    op.alter_column("router_decisions", "evaluation_state", type_=sa.String(64), existing_nullable=False)
