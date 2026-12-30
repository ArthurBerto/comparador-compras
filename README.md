# Comparador de compras domésticas

Registra notas fiscais (NFC-e de Minas Gerais) e compara, mês a mês, preços e
quantidades dos itens comprados.

É um site feito para o celular: mostra quanto cada item custou da última vez, compara com
o preço da prateleira e funciona sem internet dentro do mercado.

## Etapas

Primeira versão, em Streamlit:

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

Melhorias:

14. Marca separada do produto
15. Novo visual, com barra lateral, ilustrações e catálogo de produtos
16. Digitar notas que não estão no portal
17. Preço da embalagem em destaque
18. Consulta pelo código de barras
19. Carrinho com o total durante a compra
20. Visual mais discreto
21. Fotos dos produtos
22. Comparação entre marcas antes da primeira compra
23. Lista de marcas e tamanhos na tela do item

## Tecnologias

Python 3.13, FastAPI (Vercel), PostgreSQL (Neon) e GitHub Actions.
Os motivos estão em [docs/decisoes.md](docs/decisoes.md).

## Buscar um preço

A tela inicial do site mostra o último preço da prateleira, com o tamanho, a data e a loja.
Embaixo vem o preço que serve para comparar tamanhos: por kg, L ou un ou, se o item só tem
embalagens pequenas, por 100 g ou 100 ml.
A lista é filtrada a cada letra e aceita parte do nome, sem acentos.

- A busca olha o nome do produto, a categoria e as descrições das notas.
- Abreviações comuns são reconhecidas: "leite" encontra "LTE INT". Para incluir outra,
  edite `ABREVIACOES` em `comparador/abreviacoes.py`.
- **Tamanho estimado pela descrição** indica um item ainda sem padronizar. Confira o
  tamanho antes de confiar no preço por kg ou L.

### Comparar com o preço de hoje

Toque em um item para ver o menor preço já pago e o histórico, com o preço por kg, L ou un, o
quanto você levou e o total pago em cada compra. Em **Preço de hoje**,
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

### Digitando

Para cupom sem QR Code, ou nota que não abre no portal, use **Importar > Digitar nota**. A
nota só é salva quando a soma dos itens bate com o total pago.

- Lojas e descrições já usadas aparecem como sugestão.
- Se a nota tiver chave de acesso, preencha: ela evita duplicar a nota se depois você a
  importar do portal.
- Em **Colar itens prontos**, cada linha é um item:
  `BANANA PRATA; 1,250; KG; 4,00; 5,00`.
- O que foi digitado fica guardado no aparelho até salvar.

### Depois de importar

A nota é salva como foi lida e a tela **Notas** marca as que têm valores que não batem.
Abra uma nota para corrigir itens, loja e desconto, ou para excluí-la. Notas canceladas
ou já salvas são recusadas.

A página recebida não é armazenada, e o destinatário (nome e CPF) não é lido.

## Padronizar produtos

Na tela **Produtos**, cada descrição nova recebe uma sugestão. Confira e escolha a
categoria; na próxima nota, o item é reconhecido sozinho. Só os itens com categoria são
salvos, então dá para fazer aos poucos.

O selo **Confira** aparece quando o tipo é um palpite, feito pelas palavras da nota ou por um
código de barras já ligado. Marque a caixa se estiver certo ou corrija o que for preciso; sem
isso, o item não é salvo.

Se um código de barras está ligado ao item, o nome, a marca e a categoria do
[SI5 Global](https://global.si5.com.br) completam o que a nota não diz.

- **Produto:** use o mesmo nome para tudo que você quer comparar entre si, sem a marca.
- **Marca:** opcional. Depois da primeira vez, o site a reconhece nas próximas descrições.
  Com duas marcas ou tamanhos, a tela do item lista cada um, com foto, último preço e preço
  por kg, L ou un, do mais barato ao mais caro. Toque em um para ver só o histórico dele.
- **Contém** e **Medida:** quanto há em cada unidade vendida. Um pacote de 5 kg contém
  5 kg; uma garrafa de 900 ml contém 0,9 L.

Errou? Abra **Já padronizados** e toque em **Editar**. Mudar só a escrita do produto ou a
categoria vale para todas as marcas dele. Usar o nome de outro produto junta os dois.

## Comparar meses

Na tela **Meses**, com notas de um só mês, o site mostra o gasto e o preço médio. Com dois
meses ou mais, mostra o gasto por mês e por que ele mudou:

- **Preços:** variação do preço × quantidade média dos dois meses.
- **Quantidades:** variação da quantidade × preço médio dos dois meses.
- **Entrou ou saiu:** o que foi comprado em só um dos meses, descontos e itens sem
  padronizar.

Exemplo: 2 kg a R$ 30 passam a 3 kg a R$ 33. O gasto sobe R$ 39,00: R$ 7,50 pelo
preço e R$ 31,50 pela quantidade.

## Consultar pelo código de barras

Na tela **Buscar**, toque no botão ao lado do campo e aponte a câmera para o código.

- **Primeira vez:** o site consulta o nome no
  [Open Food Facts](https://br.openfoodfacts.org) ou, se não achar, no
  [SI5 Global](https://global.si5.com.br), e sugere qual das suas compras é aquela.
  Confirme com um toque ou escolha na lista.
- **Próximas vezes:** o item abre direto, com o que você pagou por aquela embalagem.
  Funciona sem internet.
- **Nunca comprou?** Toque em **É novo: nunca comprei**, escolha o tipo (como Arroz) e confira
  a marca e o tamanho. Digite o preço da prateleira: o site compara, por kg, L ou un, com a
  última compra de cada marca e tamanho. Só aparecem os tipos já padronizados em **Produtos**. Depois da
  nota, com a mesma marca e o mesmo tamanho, o código passa a mostrar o que você pagou.
- **Ligou errado?** Toque em **Não é este produto?** e escolha outro.
- Sem câmera, digite os números do código.

### Fotos dos produtos

Um código ligado traz também a foto da embalagem, se ela existir no
[SI5 Global](https://global.si5.com.br). Ela aparece na busca, no item, na leitura do código
e no carrinho. Sem foto, fica o desenho da categoria.

O plano grátis permite 30 consultas por dia. Cada produto gasta uma só: a foto e o nome ficam no
banco do site e vale para todos os aparelhos. Com muitos códigos novos, o resto chega nos dias
seguintes, com o site aberto na busca. Depois, as fotos funcionam sem internet. **Sair deste
aparelho** apaga só a cópia dele.

Para ligar as fotos:

1. Crie a conta e a chave em [global.si5.com.br/conta](https://global.si5.com.br/conta).
2. No Vercel, em *Settings > Environment Variables*, crie `CHAVE_DO_SI5` com a chave.
3. Publique o site de novo no Vercel.

Itens pesados na loja, como carnes e frutas, continuam na busca: a etiqueta muda a cada
pesagem. O iPhone pode pedir a permissão da câmera mais de uma vez.

## Somar o carrinho no mercado

Na tela **Buscar**, toque na barra **Carrinho** e em **Ler código**. A cada produto:

1. Confira o preço com o da prateleira. O campo já vem com o último que você pagou.
2. Ajuste a quantidade e toque em **Adicionar**. A câmera volta para o próximo produto, com
   o total do carrinho embaixo.

- **Sem código, ou por peso:** toque em **Sem código** e escolha o item. Para o que é
  vendido por kg, digite o peso, como `0,850`. Se já houver etiqueta da balança, também dá
  para usar **Por unidade**, com o total dela.
- **Nunca comprou?** Toque em **É novo: nunca comprei** e escolha o tipo, para comparar com as
  outras marcas, ou **Nenhum destes: só somar**. Depois, digite o preço.
- **Mudar ou remover:** toque no nome do item no carrinho.

O carrinho funciona sem internet e fica guardado só neste aparelho, mesmo se o site for
fechado. Descontos dados no caixa não entram na soma. Depois da compra, cadastre o cupom em
**Importar** e toque em **Esvaziar carrinho**. **Sair deste aparelho** também o apaga.

## Configurar o banco

Faça isto antes de publicar o site. Nada precisa rodar no seu computador.

1. No [Neon](https://neon.com), crie um projeto e copie o endereço de conexão
   (*Connection string*), com a opção *Connection pooling* desligada.
2. No GitHub, abra *Settings > Secrets and variables > Actions > New repository secret*.
   Nome `DATABASE_URL`, valor igual ao endereço, sem aspas.
3. Abra **Actions > Migrar banco > Run workflow** para criar as tabelas.

O passo 3 é só para a primeira vez. Depois, cada merge na `main` aplica sozinho as migrações
novas, cerca de 2 minutos depois, se os testes passarem. Se a migração falhar, nada muda no
banco e o CI aparece com erro em **Actions**. Para tentar de novo, repita o passo 3.

## Publicar o site no Vercel

1. Crie uma chave de acesso aleatória com 40 caracteres em um gerador que permita
   escolher o tamanho, como o do [Bitwarden](https://bitwarden.com/password-generator/),
   e guarde-a no seu gerenciador de senhas. O site recusa chaves com menos de 32.
2. Entre em <https://vercel.com> com sua conta do GitHub, no plano gratuito (*Hobby*), e
   importe este repositório em **Add New > Project**.
3. Antes de publicar, abra **Environment Variables** e cadastre as duas variáveis
   abaixo, somente para o ambiente **Production**:
   - `DATABASE_URL`: o endereço do Neon, sem aspas.
   - `CHAVE_DE_ACESSO`: a chave do passo 1.
4. Clique em **Deploy** e abra o endereço gerado.
5. **Confira em uma janela anônima:** o site deve pedir a chave.
6. Entre e abra **Teste de velocidade**, no rodapé da busca: ele mostra se o banco
   respondeu.

A chave é pedida uma vez por aparelho e vale por 180 dias. Se perder um aparelho, troque
`CHAVE_DE_ACESSO` e publique de novo: todos serão desconectados.

O site roda em Cleveland (`cle1`, em `vercel.json`), a mesma região do banco no Neon
(`us-east-2`). Se o banco mudar de região, mude também o site; o **Teste de
velocidade**, no rodapé da busca, mostra as duas.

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
Segredos ficam nas configurações do Vercel e do GitHub; o
[.env.example](.env.example) mostra apenas o formato. Os testes usam somente notas
fictícias.
