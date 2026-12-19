"""add fund transfers

Revision ID: fc23327135f9
Revises: 916c07ae5c37
Create Date: 2026-12-19 20:59:34.658318

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'fc23327135f9'
down_revision: Union[str, Sequence[str], None] = '916c07ae5c37'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("fund_transfers"):
        op.create_table(
            "fund_transfers",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("source_program_id", sa.Integer(), nullable=False),
            sa.Column("destination_program_id", sa.Integer(), nullable=False),
            sa.Column("admin_id", sa.Integer(), nullable=False),
            sa.Column("amount", sa.BigInteger(), nullable=False),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["source_program_id"], ["programs.id"]
            ),
            sa.ForeignKeyConstraint(
                ["destination_program_id"], ["programs.id"]
            ),
            sa.ForeignKeyConstraint(["admin_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id")
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("fund_transfers"):
        op.drop_table("fund_transfers")
