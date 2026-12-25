"""criar tabelas iniciais"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "categorias",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nome", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categorias")),
        sa.UniqueConstraint("nome", name=op.f("uq_categorias_nome")),
    )
    op.create_table(
        "lojas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cnpj", sa.String(), nullable=False),
        sa.Column("nome", sa.String(), nullable=False),
        sa.Column("tipo", sa.String(), nullable=False),
        sa.CheckConstraint(
            "cnpj ~ '^[0-9A-Z]{12}[0-9]{2}$'", name=op.f("ck_lojas_cnpj_valido")
        ),
        sa.CheckConstraint(
            "tipo IN ('supermercado', 'acougue', 'hortifruti', 'outro')",
            name=op.f("ck_lojas_tipo_valido"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lojas")),
        sa.UniqueConstraint("cnpj", name=op.f("uq_lojas_cnpj")),
    )
    op.create_table(
        "notas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("chave_acesso", sa.String(), nullable=False),
        sa.Column("loja_id", sa.Integer(), nullable=False),
        sa.Column("data_emissao", sa.Date(), nullable=False),
        sa.Column(
            "desconto",
            sa.Numeric(precision=12, scale=2),
            server_default="0",
            nullable=False,
        ),
        sa.Column("valor_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("origem", sa.String(), nullable=False),
        sa.CheckConstraint(
            "chave_acesso ~ '^[0-9]{6}[0-9A-Z]{12}[0-9]{26}$'",
            name=op.f("ck_notas_chave_valida"),
        ),
        sa.CheckConstraint(
            "origem IN ('html', 'url', 'pdf')", name=op.f("ck_notas_origem_valida")
        ),
        sa.CheckConstraint(
            "desconto >= 0", name=op.f("ck_notas_desconto_nao_negativo")
        ),
        sa.CheckConstraint(
            "valor_total >= 0", name=op.f("ck_notas_total_nao_negativo")
        ),
        sa.ForeignKeyConstraint(
            ["loja_id"], ["lojas.id"], name=op.f("fk_notas_loja_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notas")),
        sa.UniqueConstraint("chave_acesso", name=op.f("uq_notas_chave_acesso")),
    )
    op.create_table(
        "produtos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nome_padrao", sa.String(), nullable=False),
        sa.Column("categoria_id", sa.Integer(), nullable=False),
        sa.Column("unidade_base", sa.String(), nullable=False),
        sa.CheckConstraint(
            "unidade_base IN ('kg', 'L', 'un')", name=op.f("ck_produtos_unidade_valida")
        ),
        sa.ForeignKeyConstraint(
            ["categoria_id"], ["categorias.id"], name=op.f("fk_produtos_categoria_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_produtos")),
        sa.UniqueConstraint("nome_padrao", name=op.f("uq_produtos_nome_padrao")),
    )
    op.create_table(
        "apelidos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("loja_id", sa.Integer(), nullable=True),
        sa.Column("descricao_original", sa.String(), nullable=False),
        sa.Column("produto_id", sa.Integer(), nullable=False),
        sa.Column(
            "fator_conversao",
            sa.Numeric(precision=12, scale=6),
            server_default="1",
            nullable=False,
        ),
        sa.CheckConstraint(
            "fator_conversao > 0", name=op.f("ck_apelidos_fator_positivo")
        ),
        sa.ForeignKeyConstraint(
            ["loja_id"], ["lojas.id"], name=op.f("fk_apelidos_loja_id")
        ),
        sa.ForeignKeyConstraint(
            ["produto_id"], ["produtos.id"], name=op.f("fk_apelidos_produto_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_apelidos")),
        sa.UniqueConstraint(
            "descricao_original",
            "loja_id",
            name=op.f("uq_apelidos_descricao_original"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "itens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nota_id", sa.Integer(), nullable=False),
        sa.Column("produto_id", sa.Integer(), nullable=True),
        sa.Column("descricao_original", sa.String(), nullable=False),
        sa.Column("quantidade", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("unidade", sa.String(), nullable=False),
        sa.Column("preco_unitario", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("valor_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.CheckConstraint(
            "preco_unitario >= 0", name=op.f("ck_itens_preco_nao_negativo")
        ),
        sa.CheckConstraint("quantidade > 0", name=op.f("ck_itens_quantidade_positiva")),
        sa.CheckConstraint(
            "valor_total >= 0", name=op.f("ck_itens_total_nao_negativo")
        ),
        sa.ForeignKeyConstraint(
            ["nota_id"], ["notas.id"], name=op.f("fk_itens_nota_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["produto_id"], ["produtos.id"], name=op.f("fk_itens_produto_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_itens")),
    )
    op.create_index(op.f("ix_itens_nota_id"), "itens", ["nota_id"], unique=False)
    op.create_index(op.f("ix_itens_produto_id"), "itens", ["produto_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_itens_produto_id"), table_name="itens")
    op.drop_index(op.f("ix_itens_nota_id"), table_name="itens")
    op.drop_table("itens")
    op.drop_table("apelidos")
    op.drop_table("produtos")
    op.drop_table("notas")
    op.drop_table("lojas")
    op.drop_table("categorias")
