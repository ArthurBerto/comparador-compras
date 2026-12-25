# Comparador de compras domésticas

Registra notas fiscais (NFC-e de Minas Gerais) e compara, mês a mês, preços e
quantidades dos itens comprados.

**Situação:** MVP completo. O app importa notas em PDF ou HTML, padroniza os produtos
e compara meses.

## Etapas

1. Estrutura, CI e app mínimo
2. Banco de dados e migrações
3. Importar PDF, revisar e salvar
4. Apelidos, categorias e conversão de unidades
5. Comparação mensal (efeito preço × efeito quantidade)
6. Importar HTML salvo (a URL foi descartada: o portal exige captcha)

## Tecnologias

Python 3.13, Streamlit, PostgreSQL (Neon) e GitHub Actions.
Os motivos estão em [docs/decisoes.md](docs/decisoes.md).

## Importar uma nota

1. Abra a nota no portal da SEF-MG, na página **Consulta Completa**, usando o Chrome.
2. Escolha **Imprimir > Salvar como PDF**. Como alternativa, use `Ctrl+S` com o tipo
   **Página da Web, completa** e envie só o arquivo `.html`.
3. No app, envie o arquivo, escolha o tipo da loja, corrija o que for preciso na tabela
   e salve.

O app avisa quando os valores não batem e recusa notas canceladas ou já salvas.
O arquivo não é armazenado, e o destinatário (nome e CPF) não é lido.

Para corrigir uma nota já salva, exclua-a na aba **Notas** e importe o arquivo de novo.

O link do QR Code não pode ser colado no app: o portal pede um captcha antes de
mostrar a nota, e ele precisa ser resolvido por você, no navegador.

## Padronizar produtos

Na aba **Produtos**, cada descrição nova recebe uma sugestão. Confira e escolha a
categoria; na próxima nota, o item é reconhecido sozinho.

- **Produto:** use o mesmo nome para tudo que você quer comparar entre si.
- **Comparar por:** kg, L ou un.
- **Fator:** quanto cada unidade vendida contém. Pacote de 5 kg tem fator 5; garrafa
  de 900 ml, comparada em litros, tem fator 0,9.

Errou? Escolha o item em **Corrigir uma padronização** e refaça.

## Comparar meses

Na aba **Comparar**, com notas de um só mês, o app mostra o gasto e o preço médio.
Com dois meses ou mais, mostra a variação dividida em:

- **Efeito preço:** variação do preço × quantidade média dos dois meses.
- **Efeito quantidade:** variação da quantidade × preço médio dos dois meses.
- **Entrou ou saiu:** o que foi comprado em só um dos meses, descontos e itens sem
  padronizar.

Exemplo: 2 kg a R$ 30 passam a 3 kg a R$ 33. O gasto sobe R$ 39,00: R$ 7,50 pelo
preço e R$ 31,50 pela quantidade.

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

## Configurar o banco

1. No [Neon](https://neon.com), crie um projeto e copie o endereço de conexão
   (*Connection string*), com a opção *Connection pooling* desligada.
2. **No GitHub** (para as migrações): *Settings > Secrets and variables > Actions >
   New repository secret*. Nome `DATABASE_URL`, valor igual ao endereço, sem aspas.
3. **No Streamlit** (para o app): *App settings > Secrets*, com aspas:

   ```toml
   DATABASE_URL = "cole o endereço aqui"
   ```

4. No GitHub, abra **Actions > Migrar banco > Run workflow** para criar as tabelas.
5. Abra o app: ele deve mostrar "Banco conectado. Notas salvas: 0".

Repita o passo 4 sempre que um Pull Request trouxer uma migração nova.

## Verificações automáticas

Todo Pull Request passa pelo CI, visível na aba **Actions**:

- **Lint e testes:** Ruff e pytest, com um PostgreSQL descartável.
- **Busca por segredos:** Gitleaks, com regras extras para CPF e chave de NFC-e.

Os mesmos comandos, para quem quiser rodar em um Codespace:

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check . && pytest
```

O pytest exige `TEST_DATABASE_URL`, o endereço de um PostgreSQL 15 ou mais novo.
**Esse banco é apagado a cada execução: nunca use o endereço do Neon.**

## Segurança

Este repositório é público. Nunca envie senhas, CPF, nomes ou notas reais.
Segredos ficam em *App settings > Secrets*; o
[.env.example](.env.example) mostra apenas o formato. Os testes usam somente
notas fictícias.
