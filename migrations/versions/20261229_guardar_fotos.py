"""guardar as fotos dos produtos

Cria só uma tabela nova, vazia: nenhum dado existente é alterado.
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "fotos_dos_produtos",
        sa.Column("codigo", sa.String(), nullable=False),
        sa.Column("imagem", sa.LargeBinary(), nullable=True),
        sa.Column("buscada_em", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "codigo ~ '^([0-9]{8}|[0-9]{13})$'",
            name=op.f("ck_fotos_dos_produtos_codigo_valido"),
        ),
        sa.PrimaryKeyConstraint("codigo", name=op.f("pk_fotos_dos_produtos")),
    )


def downgrade() -> None:
    op.drop_table("fotos_dos_produtos")
