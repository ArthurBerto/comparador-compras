"""guardar nome, marca e categoria do catálogo

Vêm na mesma consulta da foto. As colunas novas começam vazias: nenhum dado existente
é alterado.
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

TABELA = "fotos_dos_produtos"
COLUNAS = ("nome", "marca", "categoria")


def upgrade() -> None:
    for coluna in COLUNAS:
        op.add_column(TABELA, sa.Column(coluna, sa.String(), nullable=True))


def downgrade() -> None:
    for coluna in COLUNAS:
        op.drop_column(TABELA, coluna)
