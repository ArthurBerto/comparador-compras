"""Tabelas do banco. Toda mudança aqui exige uma migração em migrations/."""

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    MetaData,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    # Nomes previsíveis permitem alterar as restrições em migrações futuras.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Loja(Base):
    __tablename__ = "lojas"
    __table_args__ = (
        # Desde julho de 2026, o CNPJ pode ter letras nas 12 primeiras posições.
        CheckConstraint("cnpj ~ '^[0-9A-Z]{12}[0-9]{2}$'", name="cnpj_valido"),
        CheckConstraint(
            "tipo IN ('supermercado', 'acougue', 'hortifruti', 'outro')",
            name="tipo_valido",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    cnpj: Mapped[str] = mapped_column(unique=True)
    nome: Mapped[str]
    tipo: Mapped[str]


class Categoria(Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(unique=True)


class Produto(Base):
    __tablename__ = "produtos"
    __table_args__ = (
        CheckConstraint("unidade_base IN ('kg', 'L', 'un')", name="unidade_valida"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome_padrao: Mapped[str] = mapped_column(unique=True)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias.id"))
    unidade_base: Mapped[str]


class Apelido(Base):
    """Liga a descrição impressa na nota a um produto padronizado."""

    __tablename__ = "apelidos"
    __table_args__ = (
        # Sem loja, o apelido vale para todas. NULLS NOT DISTINCT impede que o
        # mesmo apelido geral seja cadastrado duas vezes.
        UniqueConstraint(
            "descricao_original", "loja_id", postgresql_nulls_not_distinct=True
        ),
        CheckConstraint("fator_conversao > 0", name="fator_positivo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    loja_id: Mapped[int | None] = mapped_column(ForeignKey("lojas.id"))
    descricao_original: Mapped[str]
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    # Quantas unidades-base há em cada unidade vendida: pacote de 5 kg = 5.
    fator_conversao: Mapped[Decimal] = mapped_column(Numeric(12, 6), server_default="1")


class Nota(Base):
    __tablename__ = "notas"
    __table_args__ = (
        # O CNPJ da loja ocupa as posições 7 a 18 (parte que pode ter letras).
        CheckConstraint(
            "chave_acesso ~ '^[0-9]{6}[0-9A-Z]{12}[0-9]{26}$'", name="chave_valida"
        ),
        CheckConstraint("desconto >= 0", name="desconto_nao_negativo"),
        CheckConstraint("valor_total >= 0", name="total_nao_negativo"),
        CheckConstraint("origem IN ('html', 'url', 'pdf')", name="origem_valida"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    chave_acesso: Mapped[str] = mapped_column(unique=True)
    loja_id: Mapped[int] = mapped_column(ForeignKey("lojas.id"))
    data_emissao: Mapped[date]
    desconto: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    valor_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    origem: Mapped[str]

    loja: Mapped[Loja] = relationship()
    itens: Mapped[list["Item"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="Item.id"
    )


class Item(Base):
    __tablename__ = "itens"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="quantidade_positiva"),
        CheckConstraint("preco_unitario >= 0", name="preco_nao_negativo"),
        CheckConstraint("valor_total >= 0", name="total_nao_negativo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nota_id: Mapped[int] = mapped_column(
        ForeignKey("notas.id", ondelete="CASCADE"), index=True
    )
    # Vazio enquanto o item não tiver um produto padronizado.
    produto_id: Mapped[int | None] = mapped_column(
        ForeignKey("produtos.id"), index=True
    )
    descricao_original: Mapped[str]
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    unidade: Mapped[str]
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
