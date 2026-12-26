# Comparador de compras domésticas

Registra notas fiscais (NFC-e de Minas Gerais) e compara, mês a mês, preços e
quantidades dos itens comprados.

**Situação:** o app em Streamlit está completo: importa notas em PDF ou HTML, padroniza
os produtos e compara meses. Um site mais leve, feito para o celular, está em construção
e vai substituí-lo. Até lá, os dois usam o mesmo banco.

## Etapas

1. Estrutura, CI e app mínimo
2. Banco de dados e migrações
3. Importar PDF, revisar e salvar
4. Apelidos, categorias e conversão de unidades
5. Comparação mensal (efeito preço × efeito quantidade)
6. Importar HTML salvo (a URL foi descartada: o portal exige captcha)

Migração para o site:

7. Base no Vercel: acesso, conexão com o banco e teste de velocidade
8. Busca de preços
9. Histórico do item e preço de hoje
10. Importar pelo celular, revisar e excluir notas
11. Uso sem internet e ícone na tela inicial
12. Produtos e comparação mensal
13. Desligar o Streamlit

## Tecnologias

Python 3.13, FastAPI (Vercel), Streamlit, PostgreSQL (Neon) e GitHub Actions.
Os motivos estão em [docs/decisoes.md](docs/decisoes.md).

## Buscar um preço

A tela inicial do site mostra o último preço pago por kg, L ou un, com a data e a loja.
A lista é filtrada a cada letra e aceita parte do nome, sem acentos.

- A busca olha o nome do produto, a categoria e as descrições das notas.
- Abreviações comuns são reconhecidas: "leite" encontra "LTE INT". Para incluir outra,
  edite `ABREVIACOES` em `comparador/busca.py`.
- **Tamanho estimado pela descrição** indica um item ainda sem padronizar. Confira o
  tamanho antes de confiar no preço por kg ou L.

### Comparar com o preço de hoje

Toque em um item para ver o histórico e o menor preço já pago. Em **Preço de hoje**,
digite o valor da prateleira e, se for diferente, o tamanho da embalagem. O site compara
por kg, L ou un com a **última compra**, então vale para embalagens de tamanhos diferentes.

O preço digitado não é salvo.

### Usar sem internet

O aparelho guarda o site e a última lista de preços. A busca abre na hora com ela e se
atualiza em seguida; sem internet, mostra de quando são os preços. **Importar** e
**Notas** precisam de internet.

Para abrir pelo ícone no iPhone:

1. Abra o site no **Safari** e toque em **Compartilhar > Adicionar à Tela de Início**.
2. Abra pelo ícone e digite a chave de acesso. O ícone tem uma área própria, separada do
   Safari, por isso pede a chave de novo.
3. Espere aparecer **Preços atualizados** antes de usar sem internet.

**Sair deste aparelho** apaga os preços guardados.

## Importar uma nota

### Pelo iPhone, sem PDF

1. Aponte a câmera para o QR Code da nota e abra o link no **Safari**.
2. Resolva o captcha e espere a lista de itens aparecer.
3. Toque em **Compartilhar > Salvar nota**.

O atalho **Salvar nota** é criado uma vez, com o passo a passo da tela **Importar**. Ele
envia ao site a página que você abriu. O captcha continua sendo resolvido por você.

### Por arquivo

1. Abra a nota no portal da SEF-MG, na página **Consulta Completa**, usando o Chrome.
2. Escolha **Imprimir > Salvar como PDF**. Como alternativa, use `Ctrl+S` com o tipo
   **Página da Web, completa** e use só o arquivo `.html`.
3. Na tela **Importar**, escolha um ou vários arquivos.

### Depois de importar

A nota é salva como foi lida e a tela **Notas** marca as que têm valores que não batem.
Abra uma nota para corrigir itens, loja e desconto, ou para excluí-la. Notas canceladas
ou já salvas são recusadas.

A página recebida não é armazenada, e o destinatário (nome e CPF) não é lido.

## Padronizar produtos

Na tela **Produtos**, cada descrição nova recebe uma sugestão. Confira e escolha a
categoria; na próxima nota, o item é reconhecido sozinho. Só os itens com categoria são
salvos, então dá para fazer aos poucos.

- **Produto:** use o mesmo nome para tudo que você quer comparar entre si.
- **Contém** e **Medida:** quanto há em cada unidade vendida. Um pacote de 5 kg contém
  5 kg; uma garrafa de 900 ml contém 0,9 L.

Errou? Abra **Já padronizados**, toque em **Desfazer** e refaça.

## Comparar meses

Na tela **Meses**, com notas de um só mês, o site mostra o gasto e o preço médio. Com dois
meses ou mais, mostra o gasto por mês e por que ele mudou:

- **Preços:** variação do preço × quantidade média dos dois meses.
- **Quantidades:** variação da quantidade × preço médio dos dois meses.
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

## Publicar o site no Vercel

Nada precisa rodar no seu computador.

1. Crie uma chave de acesso aleatória com 40 caracteres em um gerador que permita
   escolher o tamanho, como o do [Bitwarden](https://bitwarden.com/password-generator/),
   e guarde-a no seu gerenciador de senhas. O site recusa chaves com menos de 32.
2. Entre em <https://vercel.com> com sua conta do GitHub, no plano gratuito (*Hobby*), e
   importe este repositório em **Add New > Project**.
3. Antes de publicar, abra **Environment Variables** e cadastre as duas variáveis
   abaixo, somente para o ambiente **Production**:
   - `DATABASE_URL`: o mesmo endereço do Neon usado no Streamlit, sem aspas.
   - `CHAVE_DE_ACESSO`: a chave do passo 1.
4. Clique em **Deploy** e abra o endereço gerado.
5. **Confira em uma janela anônima:** o site deve pedir a chave.

A chave é pedida uma vez por aparelho e vale por 180 dias. Se perder um aparelho, troque
`CHAVE_DE_ACESSO` e publique de novo: todos serão desconectados.

O site roda em Cleveland (`cle1`, em `vercel.json`), a mesma região do banco no Neon
(`us-east-2`). Se o banco mudar de região, mude também o site; o **Teste de
velocidade**, no rodapé da busca, mostra as duas.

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
node --test tests/*.test.mjs
```

O pytest exige `TEST_DATABASE_URL`, o endereço de um PostgreSQL 15 ou mais novo.
**Esse banco é apagado a cada execução: nunca use o endereço do Neon.**

## Segurança

Este repositório é público. Nunca envie senhas, CPF, nomes ou notas reais.
Segredos ficam nas configurações do Streamlit, do Vercel e do GitHub; o
[.env.example](.env.example) mostra apenas o formato. Os testes usam somente
notas fictícias.
