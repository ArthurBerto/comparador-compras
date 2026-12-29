"""ligar códigos a tipos de produto

Um código pode apontar para produto, marca e tamanho, sem depender de uma nota. As
colunas novas começam vazias: nenhum dado existente é alterado.
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

TABELA = "codigos_de_barras"


def upgrade() -> None:
    for coluna in ("descricao_original", "unidade"):
        op.alter_column(TABELA, coluna, existing_type=sa.String(), nullable=True)
    op.add_column(TABELA, sa.Column("produto_id", sa.Integer(), nullable=True))
    op.add_column(TABELA, sa.Column("marca", sa.String(), nullable=True))
    op.add_column(TABELA, sa.Column("tamanho", sa.Numeric(12, 6), nullable=True))
    op.create_foreign_key(
        op.f("fk_codigos_de_barras_produto_id"),
        TABELA,
        "produtos",
        ["produto_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(op.f("ix_codigos_de_barras_produto_id"), TABELA, ["produto_id"])
    op.create_check_constraint(
        op.f("ck_codigos_de_barras_uma_forma"),
        TABELA,
        "(descricao_original IS NOT NULL AND unidade IS NOT NULL"
        " AND produto_id IS NULL AND marca IS NULL AND tamanho IS NULL)"
        " OR (descricao_original IS NULL AND unidade IS NULL"
        " AND produto_id IS NOT NULL AND marca IS NOT NULL"
        " AND tamanho IS NOT NULL)",
    )
    op.create_check_constraint(
        op.f("ck_codigos_de_barras_tamanho_positivo"), TABELA, "tamanho > 0"
    )


def downgrade() -> None:
    # Falha, sem apagar nada, se houver códigos ligados a tipos: o formato antigo não os
    # aceita.
    for coluna in ("descricao_original", "unidade"):
        op.alter_column(TABELA, coluna, existing_type=sa.String(), nullable=False)
    op.drop_constraint(op.f("ck_codigos_de_barras_uma_forma"), TABELA)
    for coluna in ("tamanho", "marca", "produto_id"):
        op.drop_column(TABELA, coluna)
