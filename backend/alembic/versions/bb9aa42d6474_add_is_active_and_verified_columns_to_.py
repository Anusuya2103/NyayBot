"""add is_active and verified columns to authorities

Revision ID: bb9aa42d6474
Revises: 9843c9ce553a
Create Date: 2026-07-19 21:49:59.666928

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "bb9aa42d6474"
down_revision: Union[str, Sequence[str], None] = "9843c9ce553a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add is_active column
    op.add_column("authorities", sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False))
    op.create_index("ix_authorities_is_active", "authorities", ["is_active"])
    
    # Add verified column
    op.add_column("authorities", sa.Column("verified", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.create_index("ix_authorities_verified", "authorities", ["verified"])
    
    # Add source column
    op.add_column("authorities", sa.Column("source", sa.String(100), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    # Remove indexes
    op.drop_index("ix_authorities_verified", table_name="authorities")
    op.drop_index("ix_authorities_is_active", table_name="authorities")
    
    # Remove columns
    op.drop_column("authorities", "source")
    op.drop_column("authorities", "verified")
    op.drop_column("authorities", "is_active")
