"""vendor_key_and_review: add vendor_key/review_reason/category_source on transactions and review_batch_events

Revision ID: 173
Revises: 172
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "173"
down_revision = "172"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("vendor_key", sa.String(length=255), nullable=True))
    op.add_column("transactions", sa.Column("review_reason", sa.String(length=32), nullable=True))
    op.add_column("transactions", sa.Column("category_source", sa.String(length=32), nullable=True))
    op.create_index("ix_transactions_vendor_key", "transactions", ["vendor_key"])

    op.create_table(
        "review_batch_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("transaction_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rule_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("prev_category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("prev_review_reason", sa.String(length=32), nullable=True),
        sa.Column("prev_category_source", sa.String(length=32), nullable=True),
        sa.Column("new_category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["transaction_id"], ["transactions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rule_id"], ["rules.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_review_batch_events_workspace_id", "review_batch_events", ["workspace_id"])
    op.create_index("ix_review_batch_events_batch_id", "review_batch_events", ["batch_id"])


def downgrade() -> None:
    op.drop_index("ix_review_batch_events_batch_id", table_name="review_batch_events")
    op.drop_index("ix_review_batch_events_workspace_id", table_name="review_batch_events")
    op.drop_table("review_batch_events")

    op.drop_index("ix_transactions_vendor_key", table_name="transactions")
    op.drop_column("transactions", "category_source")
    op.drop_column("transactions", "review_reason")
    op.drop_column("transactions", "vendor_key")
