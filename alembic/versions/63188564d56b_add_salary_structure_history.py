"""add salary structure history

Revision ID: 63188564d56b
Revises: 9495bab471c7
Create Date: 2026-12-19 19:22:17.918418

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '63188564d56b'
down_revision: Union[str, Sequence[str], None] = '9495bab471c7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'salary_structures',
        sa.Column('effective_to', sa.Date(), nullable=True)
    )

    op.drop_index(
        op.f('ix_salary_structures_employee_id'),
        table_name='salary_structures'
    )

    op.create_index(
        op.f('ix_salary_structures_employee_id'),
        'salary_structures',
        ['employee_id'],
        unique=False
    )

    op.create_check_constraint(
        'check_salary_effective_dates',
        'salary_structures',
        'effective_to IS NULL OR effective_to >= effective_from'
    )


def downgrade() -> None:
    op.drop_constraint(
        'check_salary_effective_dates',
        'salary_structures',
        type_='check'
    )

    op.drop_index(
        op.f('ix_salary_structures_employee_id'),
        table_name='salary_structures'
    )

    op.create_index(
        op.f('ix_salary_structures_employee_id'),
        'salary_structures',
        ['employee_id'],
        unique=True
    )

    op.drop_column('salary_structures', 'effective_to')
