"""guardar códigos de barras

Cria só uma tabela nova, vazia: nenhum dado existente é alterado.
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "codigos_de_barras",
        sa.Column("codigo", sa.String(), nullable=False),
        sa.Column("descricao_original", sa.String(), nullable=False),
        sa.Column("unidade", sa.String(), nullable=False),
        sa.CheckConstraint(
            "codigo ~ '^([0-9]{8}|[0-9]{13})$'",
            name=op.f("ck_codigos_de_barras_codigo_valido"),
        ),
        sa.PrimaryKeyConstraint("codigo", name=op.f("pk_codigos_de_barras")),
    )


def downgrade() -> None:
    op.drop_table("codigos_de_barras")
