"""Dois meses de compras FICTÍCIAS para os testes de comparação."""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from comparador.modelos import Apelido, Categoria, Item, Loja, Nota, Produto


def popular(sessao: Session, meses: int = 2) -> None:
    """Grava dezembro de 2025 (R$ 75,00) e janeiro de 2026 (R$ 131,00)."""
    loja = Loja(cnpj="0" * 14, nome="Mercado Fictício", tipo="supermercado")
    carnes, mercearia = Categoria(nome="Carnes"), Categoria(nome="Mercearia")
    carne = Produto(nome_padrao="Carne", categoria=carnes, unidade_base="kg")
    arroz = Produto(nome_padrao="Arroz", categoria=mercearia, unidade_base="kg")
    cafe = Produto(nome_padrao="Café", categoria=mercearia, unidade_base="kg")
    apelidos = {
        descricao: Apelido(
            descricao_original=descricao,
            unidade=unidade,
            produto=produto,
            fator_conversao=Decimal(fator),
        )
        for descricao, unidade, produto, fator in (
            ("CARNE", "KG", carne, "1"),
            ("ARROZ 1KG", "UN", arroz, "1"),
            ("ARROZ 5KG", "UN", arroz, "5"),
            ("CAFE 500G", "UN", cafe, "0.5"),
        )
    }
    sessao.add_all(apelidos.values())
    sessao.flush()

    notas = [
        # 60 + 6 + 9 = 75
        (date(2025, 12, 31), "0", "75", [("CARNE", 2, 60), ("ARROZ 1KG", 1, 6)], 9),
        # 99 + 25 + 10 + 2 - 5 de desconto = 131
        (
            date(2026, 1, 1),
            "5",
            "131",
            [("CARNE", 3, 99), ("ARROZ 5KG", 1, 25), ("CAFE 500G", 1, 10)],
            2,
        ),
    ]
    for numero, (data, desconto, total, itens, pendente) in enumerate(notas[:meses]):
        linhas = [
            Item(
                descricao_original=descricao,
                quantidade=quantidade,
                unidade=apelidos[descricao].unidade,
                preco_unitario=Decimal(valor) / quantidade,
                valor_total=valor,
                apelido_id=apelidos[descricao].id,
            )
            for descricao, quantidade, valor in itens
        ]
        linhas.append(
            Item(
                descricao_original="SEM PRODUTO",
                quantidade=1,
                unidade="UN",
                preco_unitario=pendente,
                valor_total=pendente,
            )
        )
        sessao.add(
            Nota(
                chave_acesso="31" + str(numero).zfill(42),
                loja=loja,
                data_emissao=data,
                desconto=Decimal(desconto),
                valor_total=Decimal(total),
                origem="pdf",
                itens=linhas,
            )
        )
    sessao.commit()
