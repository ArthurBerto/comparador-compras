"""aceitar notas digitadas

Uma nota digitada pode não ter chave de acesso, e a loja dela, não ter CNPJ. Nenhum dado
existente é alterado.
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("lojas", "cnpj", existing_type=sa.String(), nullable=True)
    op.alter_column("notas", "chave_acesso", existing_type=sa.String(), nullable=True)
    op.drop_constraint(op.f("ck_notas_origem_valida"), "notas")
    op.create_check_constraint(
        op.f("ck_notas_origem_valida"),
        "notas",
        "origem IN ('html', 'url', 'pdf', 'digitada')",
    )
    op.create_check_constraint(
        op.f("ck_notas_chave_presente"),
        "notas",
        "chave_acesso IS NOT NULL OR origem = 'digitada'",
    )


def downgrade() -> None:
    # Falha, sem apagar nada, se houver notas digitadas: o formato antigo não as aceita.
    op.drop_constraint(op.f("ck_notas_chave_presente"), "notas")
    op.drop_constraint(op.f("ck_notas_origem_valida"), "notas")
    op.create_check_constraint(
        op.f("ck_notas_origem_valida"), "notas", "origem IN ('html', 'url', 'pdf')"
    )
    op.alter_column("notas", "chave_acesso", existing_type=sa.String(), nullable=False)
    op.alter_column("lojas", "cnpj", existing_type=sa.String(), nullable=False)
