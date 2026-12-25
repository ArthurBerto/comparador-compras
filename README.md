# Comparador de compras domésticas

Registra notas fiscais (NFC-e de Minas Gerais) e compara, mês a mês, preços e
quantidades dos itens comprados.

**Situação:** etapa 1 de 6. O app abre, mas ainda não importa notas.

## Etapas

1. Estrutura, CI e app mínimo
2. Banco de dados e migrações
3. Importar HTML, revisar e salvar
4. Apelidos, categorias e conversão de unidades
5. Comparação mensal (efeito preço × efeito quantidade)
6. Importar por URL do QR Code e PDF

## Tecnologias

Python 3.13, Streamlit, PostgreSQL (Neon, a partir da etapa 2) e GitHub Actions.
Os motivos estão em [docs/decisoes.md](docs/decisoes.md).

## Publicar no Streamlit Community Cloud

Nada precisa rodar no seu computador.

1. Entre em <https://share.streamlit.io> com sua conta do GitHub.
2. Crie um app a partir deste repositório: branch `main`, arquivo
   `streamlit_app.py`. Nas opções avançadas, escolha Python 3.13.
3. Nas configurações de compartilhamento do app, restrinja o acesso a pessoas
   específicas e deixe somente o seu e-mail.
4. **Confira em uma janela anônima:** o app deve pedir login. Não cadastre dados
   reais enquanto isso não acontecer.

Cada merge na `main` atualiza o app automaticamente.

## Verificações automáticas

Todo Pull Request passa pelo CI, visível na aba **Actions**:

- **Lint e testes:** Ruff e pytest.
- **Busca por segredos:** Gitleaks, com regras extras para CPF e chave de NFC-e.

Os mesmos comandos, para quem quiser rodar em um Codespace:

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check . && pytest
```

## Segurança

Este repositório é público. Nunca envie senhas, CPF, nomes ou notas reais.
Segredos ficam em *App settings > Secrets*; o
[.env.example](.env.example) mostra apenas o formato. Os testes usam somente
notas fictícias.
