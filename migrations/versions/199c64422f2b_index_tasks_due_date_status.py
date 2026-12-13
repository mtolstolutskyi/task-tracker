from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '199c64422f2b'
down_revision: Union[str, Sequence[str], None] = '52546b034660'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('tasks', schema=None) as batch_op:
        batch_op.create_index('ix_tasks_due_date_status', ['due_date', 'status'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('tasks', schema=None) as batch_op:
        batch_op.drop_index('ix_tasks_due_date_status')
