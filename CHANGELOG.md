# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [Não lançado]

### Adicionado

- **Total pago e quantidade levada** em cada compra do histórico, ao lado do preço por kg, L ou
  un.
- **Tipo sugerido** na tela **Produtos**: o site reconhece o produto pelas palavras da nota,
  mesmo abreviadas, e pelos códigos de barras já ligados. O palpite só é salvo depois de
  conferido.
- **Nome, marca e categoria do SI5 Global** completam os itens sem padronizar que têm código de
  barras ligado, e dão o nome do produto quando o Open Food Facts não o conhece.
  **Exige rodar o workflow Migrar banco.**
- **Marcas e tamanhos** na tela do item: cada um com foto, último preço e preço por kg, L ou un,
  do mais barato ao mais caro. O preço de hoje também se compara com outros tamanhos da mesma
  marca.
- **Comparação com outras marcas** ao ler um código nunca comprado: escolha o tipo, confira
  marca e tamanho e veja o preço da prateleira contra a última compra de cada marca, no item e
  no carrinho. **Exige rodar o workflow Migrar banco.**
- **Foto dos produtos** com código de barras ligado, quando existe no SI5 Global. Fica
  guardada no banco e no aparelho; sem foto, continua o desenho da categoria.
  **Exige rodar o workflow Migrar banco e cadastrar CHAVE_DO_SI5 no Vercel.**
- **Carrinho** na tela **Buscar**: leia os códigos no mercado, confira os preços e acompanhe
  o total antes do caixa. Aceita itens por peso e sem código, e funciona sem internet.
- Consulta pelo código de barras: a câmera lê o código e o site mostra quanto você pagou da
  última vez, mesmo sem internet. Na primeira leitura, ele sugere qual é o produto.
  **Exige rodar o workflow Migrar banco.**
- Tela **Digitar nota**, para cupom sem QR Code ou nota que não abre no portal.
  **Exige rodar o workflow Migrar banco.**
- Novo visual: barra embaixo no celular e menu na lateral no computador, ilustrações por
  categoria e números de destaque.
- **Notas** agrupadas por mês, com o total de cada um e filtro do que falta conferir ou
  padronizar. A nota aberta parece um cupom e mostra o produto de cada item.
- **Produtos** com catálogo, busca e filtro por categoria.
- Filtro por categoria na tela **Buscar**.
- Marca separada do produto, opcional, com o último preço de cada marca na tela do item.
  **Exige rodar o workflow Migrar banco.**
- Edição de itens já padronizados.
- Tela **Produtos** no site, com link direto a partir de um item sem padronizar.
- Tela **Meses** no site: gasto por mês, causas da mudança, categorias e itens.
- Busca e preço de hoje funcionam sem internet, com os últimos preços guardados no
  aparelho e a data deles na tela.
- Ícone na tela inicial do celular.
- Importação pelo iPhone, sem PDF: um atalho envia a página aberta pelo QR Code.
- Leitura do resumo da nota, a página que abre pelo QR Code.
- Envio de vários arquivos de uma vez, lista, correção e exclusão de notas no site.
- Mais abreviações reconhecidas na busca, como "CH", "QJO MUSS" e "NECT".
- Tela do item no site, com histórico, menor preço já pago e comparação com o preço de
  hoje, em R$ e em porcentagem.
- Busca de preços na tela inicial do site: filtra a cada letra, ignora acentos e
  reconhece abreviações das notas.
- Base do novo site no Vercel, com chave de acesso, tema claro e escuro e teste de
  velocidade. **Exige cadastrar `DATABASE_URL` e `CHAVE_DE_ACESSO` no Vercel.**
- Importação da Consulta Completa salva em HTML.
- Comparação entre dois meses, por item e categoria, separando o efeito do preço do
  efeito da quantidade.
- Resumo do mês, com gasto e preço médio.
- Padronização de produtos com categoria, unidade comparável e fator de conversão.
- Reconhecimento automático de itens já padronizados ao importar uma nota.
- Lista de notas salvas, com exclusão.
- Aviso no app quando falta rodar uma migração.
- Importação de NFC-e de MG em PDF, com revisão dos itens antes de salvar.
- Avisos quando quantidade, preço, desconto e total não batem.
- Detecção de chaves de acesso no formato pontuado do portal.
- Tabelas de lojas, notas, itens, produtos, apelidos e categorias.
- Recusa de nota duplicada pelo banco.
- Workflow manual **Migrar banco**.
- Situação da conexão com o banco na tela inicial.
- App Streamlit mínimo.
- CI com lint, testes e busca por segredos e dados pessoais.
- Documentação inicial e modelo de variáveis de ambiente.

### Removido

- App em Streamlit. O site no Vercel faz tudo o que ele fazia, com os mesmos dados.

### Corrigido

- O site troca para a versão nova assim que ela chega ao aparelho. Antes, continuava na tela
  antiga até ser fechado e aberto de novo.
- Na nota digitada, o total passa a ser o valor pago quando o informado é o de antes do desconto,
  também ao corrigir o desconto depois.
- O gráfico do histórico não mostra mais subida entre compras com o mesmo preço por kg. A
  diferença vinha do arredondamento do total da nota.
- O site avisa que falta rodar o Migrar banco, em vez de culpar a internet.
- Campos de data e listas com o tamanho certo no iPhone.
- A chave da nota é encontrada mesmo quando o Safari transforma partes dela em links.
- O atalho do iPhone funciona mesmo que o corretor troque "pagina" por "Página", e as
  mensagens de erro dizem o que ajustar nele.

### Alterado

- A migração do banco roda sozinha depois de cada merge, se os testes passarem. O workflow
  **Migrar banco** continua disponível para rodar à mão.
- Visual mais discreto: letras, desenhos e sombras menores em todas as telas, com as mesmas
  cores e a mesma organização.
- O preço da embalagem vem em destaque. O preço comparável de itens pequenos passa a ser por
  100 g ou 100 ml, e não por kg ou L.
- No site, a nota é salva ao ser enviada, e a revisão é feita depois.
- O teste de velocidade do site passou para uma página própria.
- Os itens passam a apontar para o apelido, e não mais para o produto. **Exige
  rodar o workflow Migrar banco.**
- O apelido passa a ser identificado por descrição e unidade, e vale para todas as
  lojas.
