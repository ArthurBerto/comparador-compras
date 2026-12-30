"""Tabelas do banco. Toda mudança aqui exige uma migração em migrations/."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    MetaData,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Versão da última migração. O app a compara com a do banco para avisar quando
# falta rodar o workflow Migrar banco.
VERSAO_DO_BANCO = "0008"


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
    # Vazio só em lojas de notas digitadas sem chave de acesso.
    cnpj: Mapped[str | None] = mapped_column(unique=True)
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

    categoria: Mapped[Categoria] = relationship()


class Apelido(Base):
    """Liga a descrição e a unidade impressas na nota a um produto padronizado.

    A unidade faz parte da chave porque o fator depende dela: a mesma uva pode ser
    vendida por kg em um dia e por bandeja (UN) em outro.
    """

    __tablename__ = "apelidos"
    __table_args__ = (
        UniqueConstraint("descricao_original", "unidade"),
        CheckConstraint("fator_conversao > 0", name="fator_positivo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    descricao_original: Mapped[str]
    unidade: Mapped[str]
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    # Fica aqui, e não no produto, para o mesmo produto juntar várias marcas.
    marca: Mapped[str | None]
    # Quantas unidades-base há em cada unidade vendida: pacote de 5 kg = 5.
    fator_conversao: Mapped[Decimal] = mapped_column(Numeric(12, 6), server_default="1")

    produto: Mapped[Produto] = relationship()


class Nota(Base):
    __tablename__ = "notas"
    __table_args__ = (
        # O CNPJ da loja ocupa as posições 7 a 18 (parte que pode ter letras).
        CheckConstraint(
            "chave_acesso ~ '^[0-9]{6}[0-9A-Z]{12}[0-9]{26}$'", name="chave_valida"
        ),
        CheckConstraint("desconto >= 0", name="desconto_nao_negativo"),
        CheckConstraint("valor_total >= 0", name="total_nao_negativo"),
        CheckConstraint(
            "origem IN ('html', 'url', 'pdf', 'digitada')", name="origem_valida"
        ),
        CheckConstraint(
            "chave_acesso IS NOT NULL OR origem = 'digitada'", name="chave_presente"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    chave_acesso: Mapped[str | None] = mapped_column(unique=True)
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
    # Vazio enquanto o item não for padronizado. O produto e o fator vêm do
    # apelido, então corrigir um apelido corrige todos os itens ligados a ele.
    apelido_id: Mapped[int | None] = mapped_column(
        ForeignKey("apelidos.id", ondelete="SET NULL"), index=True
    )
    descricao_original: Mapped[str]
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    unidade: Mapped[str]
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class CodigoDeBarras(Base):
    """Diz o que é o código da embalagem, de uma de duas formas.

    - Já comprado: a descrição e a unidade impressas na nota. Não aponta para o produto
      nem para o apelido, então mexer na padronização nunca perde o código.
    - Nunca comprado: o produto (o tipo, como Arroz), a marca e o tamanho.
    """

    __tablename__ = "codigos_de_barras"
    __table_args__ = (
        CheckConstraint("codigo ~ '^([0-9]{8}|[0-9]{13})$'", name="codigo_valido"),
        CheckConstraint(
            "(descricao_original IS NOT NULL AND unidade IS NOT NULL"
            " AND produto_id IS NULL AND marca IS NULL AND tamanho IS NULL)"
            " OR (descricao_original IS NULL AND unidade IS NULL"
            " AND produto_id IS NOT NULL AND marca IS NOT NULL"
            " AND tamanho IS NOT NULL)",
            name="uma_forma",
        ),
        CheckConstraint("tamanho > 0", name="tamanho_positivo"),
    )

    codigo: Mapped[str] = mapped_column(primary_key=True)
    descricao_original: Mapped[str | None]
    unidade: Mapped[str | None]
    produto_id: Mapped[int | None] = mapped_column(
        ForeignKey("produtos.id", ondelete="CASCADE"), index=True
    )
    marca: Mapped[str | None]
    # Na unidade-base do produto: um pacote de 2 kg = 2.
    tamanho: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))


class FotoDoProduto(Base):
    """O que o catálogo sabe da embalagem: a foto, o nome, a marca e a categoria.

    Fica no banco para cada código gastar uma consulta só.
    """

    __tablename__ = "fotos_dos_produtos"
    __table_args__ = (
        CheckConstraint("codigo ~ '^([0-9]{8}|[0-9]{13})$'", name="codigo_valido"),
    )

    codigo: Mapped[str] = mapped_column(primary_key=True)
    imagem: Mapped[bytes | None]  # WebP; vazio quando o catálogo não tem a foto
    buscada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # None: ainda não perguntado, nas fotos guardadas antes destas colunas.
    # "": o catálogo não informa.
    nome: Mapped[str | None]
    marca: Mapped[str | None]
    categoria: Mapped[str | None]
