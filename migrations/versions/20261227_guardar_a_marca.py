"""guardar a marca

A coluna começa vazia: nenhum dado existente é alterado.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("apelidos", sa.Column("marca", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("apelidos", "marca")
