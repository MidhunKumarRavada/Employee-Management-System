"""create payroll table

Revision ID: b95f208b66c7
Revises: 3c4c7f63dc65
"""

from typing import Sequence, Union

from alembic import op

revision: str = "b95f208b66c7"
down_revision: Union[str, Sequence[str], None] = "3c4c7f63dc65"
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass