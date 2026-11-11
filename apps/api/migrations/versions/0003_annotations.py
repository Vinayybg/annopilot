"""annotations and annotation events

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-11
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "annotations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "image_id", sa.Integer(), sa.ForeignKey("images.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "class_id",
            sa.Integer(),
            sa.ForeignKey("label_classes.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("bbox_x", sa.Float(), nullable=False),
        sa.Column("bbox_y", sa.Float(), nullable=False),
        sa.Column("bbox_w", sa.Float(), nullable=False),
        sa.Column("bbox_h", sa.Float(), nullable=False),
        sa.Column("polygon", sa.JSON(), nullable=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("model_name", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_annotations_image_id", "annotations", ["image_id"])
    op.create_index("ix_annotations_class_id", "annotations", ["class_id"])
    op.create_table(
        "annotation_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("image_id", sa.Integer(), nullable=False),
        sa.Column("annotation_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("data", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_annotation_events_project_id", "annotation_events", ["project_id"])
    op.create_index("ix_annotation_events_image_id", "annotation_events", ["image_id"])


def downgrade() -> None:
    op.drop_index("ix_annotation_events_image_id", table_name="annotation_events")
    op.drop_index("ix_annotation_events_project_id", table_name="annotation_events")
    op.drop_table("annotation_events")
    op.drop_index("ix_annotations_class_id", table_name="annotations")
    op.drop_index("ix_annotations_image_id", table_name="annotations")
    op.drop_table("annotations")
