"""ligar itens a apelidos

Nenhuma tela gravava apelidos nem itens.produto_id até aqui, então as colunas
removidas estão vazias e nenhum dado é perdido.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("uq_apelidos_descricao_original", "apelidos")
    op.drop_column("apelidos", "loja_id")
    op.add_column("apelidos", sa.Column("unidade", sa.String(), nullable=False))
    op.create_unique_constraint(
        "uq_apelidos_descricao_original", "apelidos", ["descricao_original", "unidade"]
    )

    op.drop_column("itens", "produto_id")
    op.add_column("itens", sa.Column("apelido_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_itens_apelido_id",
        "itens",
        "apelidos",
        ["apelido_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_itens_apelido_id", "itens", ["apelido_id"])


def downgrade() -> None:
    # Falha, sem apagar nada, se houver apelidos iguais em unidades diferentes:
    # o formato antigo não consegue guardá-los.
    op.drop_column("itens", "apelido_id")
    op.add_column("itens", sa.Column("produto_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_itens_produto_id", "itens", "produtos", ["produto_id"], ["id"]
    )
    op.create_index("ix_itens_produto_id", "itens", ["produto_id"])

    op.drop_constraint("uq_apelidos_descricao_original", "apelidos")
    op.drop_column("apelidos", "unidade")
    op.add_column("apelidos", sa.Column("loja_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_apelidos_loja_id", "apelidos", "lojas", ["loja_id"], ["id"]
    )
    op.create_unique_constraint(
        "uq_apelidos_descricao_original",
        "apelidos",
        ["descricao_original", "loja_id"],
        postgresql_nulls_not_distinct=True,
    )
