"""Configuração do Alembic. O endereço do banco vem de DATABASE_URL."""

from alembic import context

from comparador.banco import criar_engine
from comparador.modelos import Base

with criar_engine().connect() as conexao:
    context.configure(connection=conexao, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
