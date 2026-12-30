# Decisões

Registro curto do que foi escolhido e por quê.

## 1. Streamlit no Community Cloud (substituída pela decisão 24)

Permite fazer a interface só com Python e publicar de graça a cada merge.
**Custo:** o app dorme após 12 horas sem uso, e o plano gratuito limita os apps
privados.

## 2. PostgreSQL no Neon

O banco gratuito dorme quando ocioso e acorda sozinho na próxima conexão.

## 3. Repositório público, dados privados

Serve de portfólio e permite proteger a `main` de graça. Nenhum dado de compra
entra no Git: `.gitignore` bloqueia arquivos de nota, e o CI procura segredos,
CPF e chaves de acesso.
**Custo:** o CI só avisa depois do push. Um dado exposto deve ser considerado
vazado, mesmo que o commit seja apagado.

## 4. Ruff e pytest

O Ruff faz lint e formatação em uma só ferramenta. O pytest é o padrão em Python.

## 5. Versões fixadas

Dependências diretas têm versão exata, e as actions são fixadas pelo hash do
commit, porque uma tag pode ser alterada pelo autor.
**Custo:** as atualizações são manuais.

## 6. HTML antes de URL e PDF (substituída pela decisão 11)

A consulta pelo QR Code pode exigir captcha, que não será contornado. O HTML
salvo pelo usuário não depende disso, então é implementado primeiro.

## 7. Migrações com Alembic, aplicadas manualmente (alterada pela decisão 60)

A estrutura do banco é versionada junto com o código. A migração roda pelo
workflow **Migrar banco**, e não ao abrir o app nem a cada merge, para que alterar
o banco real seja sempre um ato consciente.
**Custo:** é preciso lembrar de rodá-lo; o app avisa se as tabelas não existirem.

## 8. Regras garantidas pelo banco

Nota duplicada, quantidade zero e valores negativos são recusados por restrições
do PostgreSQL. Assim, a regra vale mesmo se houver um erro no código do app.

## 9. Testes em PostgreSQL de verdade

SQLite seria mais simples, mas não tem os mesmos tipos e restrições. O CI sobe um
PostgreSQL descartável. Os testes usam `TEST_DATABASE_URL`, uma variável separada,
para não apagar o banco real por engano.

## 10. CNPJ e chave de acesso aceitam letras

Desde julho de 2026, novos CNPJs podem ter letras nas 12 primeiras posições, e
elas também aparecem na chave de acesso da nota.

## 11. PDF antes de HTML e URL

A primeira nota real disponível foi um PDF salvo pelo Chrome, com texto legível.
Começar por ele permitiu validar o leitor com um caso real.
**Custo:** PDFs de outros navegadores não foram testados, e fotos não funcionam.

## 12. pdfplumber para ler o PDF

Lê as tabelas pela posição das células. Assim, uma descrição quebrada em duas
linhas não se mistura com os outros campos.

## 13. Na dúvida, recusar ou avisar

Se a numeração dos itens tiver falhas ou um valor vier em formato inesperado, a
nota é recusada, para não salvar dados errados em silêncio. Diferenças de valor
apenas geram avisos, porque podem ter motivo legítimo, como acréscimos.

## 14. Desconto sugerido

A Consulta Completa não mostra o desconto na aba usada. O app sugere a diferença
entre a soma dos itens e o total da nota, e o usuário confirma.

## 15. Itens apontam para o apelido

O produto e o fator de conversão ficam só no apelido. Corrigir um apelido corrige
todas as compras ligadas a ele, sem risco de cópias divergentes.

## 16. Apelido identificado por descrição e unidade, sem loja

A mesma descrição pode ser vendida por kg ou por bandeja, com fatores diferentes,
então a unidade faz parte da identificação. A loja, prevista no plano, foi retirada
para que cada descrição seja padronizada uma única vez.
**Custo:** se duas lojas usarem o mesmo texto e unidade para embalagens de tamanhos
diferentes, o app não as distingue. Se isso ocorrer, a loja pode voltar.

## 17. Sugestões por regras simples

Uma expressão regular encontra o tamanho na descrição ("5KG", "900ML", "12X1L").
O usuário sempre confere antes de salvar.

## 18. O app confere a versão do banco

O deploy não espera a migração, então o código pode chegar antes. O app compara as
versões e avisa, em vez de falhar no meio do uso.

## 19. Efeitos calculados pela média dos dois meses

Usar só a quantidade antiga ou só a nova favoreceria um dos meses ou deixaria uma
sobra sem explicação. Com a média, os efeitos somam exatamente a variação.

## 20. Descontos fora do preço dos itens

O desconto é da nota inteira e não se sabe a qual item pertence. Ele aparece em uma
linha própria, para o total conferir com o que foi pago.
**Custo:** o preço de um item em promoção pode parecer maior do que o pago.

## 21. Testes com dois meses fictícios

A comparação foi validada com dados fictícios, porque só havia notas reais de um mês.

## 22. Sem importação pela URL do QR Code

Em 25/12/2026, as páginas do portal da SEF-MG para consulta por chave e por QR Code
exigiam reCAPTCHA. Ele existe para impedir acesso automático e não será contornado.
O usuário abre a nota no navegador e envia o PDF ou o HTML.

## 23. HTML e PDF usam as mesmas regras

Cada formato só extrai texto e tabelas; a interpretação da nota é uma só. Um teste
garante que os dois dão o mesmo resultado.
**Custo:** o leitor de HTML foi feito a partir da estrutura guardada no PDF real,
que indica tabelas HTML comuns, mas não foi testado com um HTML real.

## 24. Site próprio no lugar do Streamlit

O uso principal passou a ser dentro do mercado, pelo celular. O Streamlit baixa 2,4 MB,
levou 14,6 s para abrir em um 4G lento simulado, só busca após o Enter e dorme depois de
12 horas sem uso. O novo site usa FastAPI e HTML gerado no servidor, sem framework de
JavaScript. As regras em `comparador/` e o banco são reaproveitados.
**Custo:** as telas precisam ser refeitas. O Streamlit continua no ar até o fim da
migração.

## 25. Vercel, na mesma região do banco

O plano gratuito aceita Python e não exige um toque para "acordar" o site. O servidor
deve ficar na mesma região do banco, porque cada página faz mais de uma consulta.
Com o site em São Paulo e o banco em Ohio (`us-east-2`), a consulta levou 626 ms dos
0,8 s de abertura. Por isso, o site foi para `cle1`, o código do Vercel para `us-east-2`.
**Custo:** o plano gratuito é só para uso pessoal e não comercial, e cada acesso vai até
os Estados Unidos. Trazer o banco para São Paulo exigiria outro projeto no Neon.

## 26. Uma chave de acesso, sem cadastro de usuários

Há um só usuário, então basta uma chave longa e aleatória. O aparelho recebe um cookie
assinado, que o JavaScript não lê e que não contém a chave. Toda página exige acesso por
padrão; só o login e os arquivos de estilo são públicos.
**Custo:** não dá para desconectar um só aparelho; trocar a chave desconecta todos.

## 27. Dependências separadas (substituída pela decisão 40)

O Vercel lê o `pyproject.toml` e o Streamlit lê o `requirements.txt`. Assim, o site não
instala o Streamlit. O CI instala os dois juntos e falha se as versões divergirem.

## 28. A busca roda no aparelho

O site envia a lista de preços uma vez e o celular filtra a cada letra, sem esperar a
internet. A lista também poderá ser guardada para uso sem sinal.
**Custo:** a lista inteira é baixada a cada abertura: 119 KB, sem compressão, para 407
itens fictícios.

## 29. Abreviações em uma lista fixa

As notas abreviam sem padrão. Uma lista no código cobre os casos comuns e funciona antes
da padronização. Uma abreviação pode ter mais de um significado, porque ela só amplia a
busca e nunca muda preços.
**Custo:** abreviações fora da lista só são encontradas depois de padronizar o item.

## 30. Itens sem padronizar aparecem na busca

Eles usam o tamanho lido da descrição e levam um aviso. Escondê-los deixaria a busca
incompleta justamente logo depois de importar uma nota.

## 31. O item abre na mesma página

O histórico vem junto com a lista de preços, então abrir um item não depende da internet.
O item fica no endereço (`#...`), e o "voltar" do celular retorna à busca.
**Custo:** a lista fica maior a cada compra. Se pesar, dá para limitar o histórico enviado.

## 32. Preço de hoje comparado por kg, L ou un

Comparar só o valor da prateleira enganaria quando a embalagem muda de tamanho. O tamanho
já vem preenchido com o da última compra. Diferenças menores que um centavo por kg, L ou
un contam como preço igual, porque vêm de arredondamento.

## 33. Atalho do iPhone envia a página aberta

O usuário abre a nota no Safari e resolve o captcha; o atalho envia ao site a página que
já está na tela. Isso elimina o PDF sem contornar o captcha (decisão 22).
O atalho usa uma chave própria, que só permite enviar notas: se ela vazar, ninguém vê os
dados. A página recebida, que pode ter o CPF, é lida na memória e descartada.
**Custo:** o atalho é criado à mão, uma vez, e só funciona no Safari.

## 34. Salvar primeiro, revisar depois

No site, a nota é salva ao ser enviada, para cadastrar muitas em sequência. Os dados vêm
do portal, e não de uma foto, então erros são raros. Os avisos da decisão 13 continuam: a
lista marca as notas em que os valores não batem, e tudo pode ser corrigido ou excluído.
O tipo da loja é sugerido pelo nome.

## 35. Leitura do resumo da nota

A página do QR Code não mostra o preço unitário, que é calculado (total ÷ quantidade). O
leitor confere o número de itens com o rodapé, a chave pelo dígito verificador e a data
pelo mês gravado na chave. Se algo faltar, a nota é recusada com o motivo.
**Custo:** a tabela de itens foi conferida com uma captura de tela real, mas não o topo
da página. Se o nome da loja não for encontrado, entra o CNPJ, que pode ser corrigido.

## 36. Preços guardados no aparelho

O sinal dentro do mercado costuma ser ruim. A busca já rodava no aparelho (decisão 28),
então bastou guardar o site e a última lista. Ela aparece na hora e é atualizada em
seguida, com a data sempre visível. Sem biblioteca: são recursos do próprio navegador.
**Custo:** quem usar o celular desbloqueado vê os preços, as lojas e as datas guardados.
Nome e CPF não estão entre eles. Sair, ou perder o acesso, apaga a lista na próxima vez
que o site abrir com internet.

## 37. Cada versão do site é guardada inteira

O aparelho baixa todos os arquivos de uma versão antes de trocar a anterior. Assim, uma
página nova nunca roda com um script antigo.
**Custo:** depois de publicar, a primeira abertura ainda mostra a versão anterior. A nova
aparece na abertura seguinte.

## 38. Gráficos prontos no servidor

Os gráficos da tela Meses são desenhos SVG simples, feitos no servidor. O celular não
baixa nenhuma biblioteca, e os mesmos valores aparecem em texto ao lado.
**Custo:** não há interação, como aproximar ou filtrar no gráfico.

## 39. Vermelho e verde sempre com sinal

Na tela Meses, gastar mais é vermelho com ▲ e +, e gastar menos é verde com ▼ e −. As
barras também mudam de lado. Assim, a cor nunca é a única pista.

## 40. Streamlit desligado

O site faz tudo o que o Streamlit fazia. Manter os dois dobraria o trabalho de cada
mudança e deixaria a senha do banco guardada em mais um serviço. O `pyproject.toml` passa
a ser a única lista de dependências do app.
**Custo:** não há mais uma tela reserva se o site falhar. O código antigo continua no
histórico do Git.

## 41. Marca ligada à descrição da nota

O mesmo produto junta várias marcas, então o histórico e a comparação mensal continuam
somando todas. Se a marca ficasse no produto, "Leite Itambé" e "Leite Porto Alegre" seriam
dois produtos sem comparação entre si.
**Custo:** se a nota não traz a marca na descrição, marcas diferentes com o mesmo texto não
podem ser separadas.

## 42. Visual sem depender de outros serviços

As ilustrações são desenhos SVG próprios, em um arquivo de cerca de 11 KB, e a letra
Figtree (licença OFL) fica no próprio site, com 19 KB. Os dois são guardados no aparelho e
aparecem sem internet. Fotos de produtos pesariam mais e dependeriam de outro serviço.
**Custo:** a ilustração é da categoria, e não do produto: banana e tomate usam a mesma.

O verde virou a cor do site, mas "mais barato" continua com ▼ e texto, para não depender
da cor (decisão 39).

## 43. Notas digitadas, e não lidas da foto

Um cupom não fiscal não tem chave nem CNPJ, e uma nota emitida em contingência pode demorar
a aparecer no portal. As duas entram digitadas. Ler a foto automaticamente exigiria um
serviço pago, e papel térmico apagado gera números errados.

Por isso a chave e o CNPJ deixam de ser obrigatórios no banco, mas só para notas com a
origem "digitada". Sem a chave, duas notas da mesma loja, na mesma data e com o mesmo total
são consideradas a mesma.
**Custo:** duas compras realmente iguais no mesmo dia não podem ser salvas separadas.

## 44. Preço da embalagem em destaque

"R$ 72,05/kg" em um chocolate de R$ 2,99 assusta e não é o preço que está na prateleira. A
busca passa a destacar o preço da embalagem, e o comparável vem embaixo. Se todas as compras
do item têm menos de 1 kg ou 1 L, ele é por 100 g ou 100 ml.

Na tela do item e em **Meses**, vale o preço da embalagem quando ela tem sempre o mesmo
tamanho. Com tamanhos diferentes, o destaque é o comparável: sem isso, um pacote menor
pareceria sempre o mais barato. As contas e os dados salvos não mudam.
**Custo:** a regra existe em dois lugares, no navegador e no servidor.

## 45. Leitor de códigos dentro do site

O Safari do iPhone ainda não oferece um leitor de códigos ligado por padrão (conferido em
28/12/2026). O site leva uma cópia do ZXing, gratuito e aberto, que lê a câmera no próprio
aparelho: nenhuma imagem é enviada. A cópia fica no repositório, e não em outro serviço,
para funcionar sem internet.
**Custo:** são cerca de 400 KB comprimidos, baixados uma vez e guardados à parte. A regra de
segurança do site passa a aceitar WebAssembly, o formato do leitor. O iPhone pode pedir a
permissão da câmera de novo, e o site não controla isso.

## 46. Código ligado à descrição da nota

O código aponta para a descrição e a unidade da nota, e não para o produto. É a descrição que
diz a marca e o tamanho, então o preço mostrado é o daquela embalagem. Padronizar, corrigir ou
desfazer não perde o código.
**Custo:** se outra loja descreve o mesmo produto de outro jeito, "Você pagou" mostra só a
descrição ligada; o histórico logo abaixo traz as duas. Se a descrição for corrigida na nota, o
site pergunta de novo.

## 47. Open Food Facts só para sugerir

É um banco aberto, gratuito e sem chave, mas tinha cerca de 39 mil produtos do Brasil em
28/12/2026: muitos vão faltar. Por isso ele só ordena as sugestões, e a pessoa confirma. A
consulta sai do servidor e leva só o código. O nome recebido é mostrado com a fonte e não é
salvo.
**Custo:** o limite é de 15 consultas por minuto por endereço, e o do Vercel pode ser dividido
com outros sites. Se a consulta falhar, resta escolher na lista.

## 48. Código ligado sem internet

A ligação vale na hora no aparelho e é enviada quando o site abrir com sinal. Ela só sai da fila
depois de voltar na lista do site, então não se perde no caminho.
**Custo:** até o envio, os outros aparelhos não conhecem o código.

## 49. Carrinho só no aparelho

O carrinho precisa funcionar sem sinal e não pode sumir no meio da compra. Por isso ele é
guardado no próprio aparelho a cada mudança, sem banco e sem migração. O registro oficial da
compra continua sendo o cupom, cadastrado depois. Ele abre na página da busca, que já funciona
sem internet e já tem os preços e o leitor.
**Custo:** o carrinho não aparece em outro aparelho. Se o acesso vencer, ele continua guardado,
ao contrário dos preços, para não se perder durante a compra. O nome sugerido pelo Open Food
Facts pode ficar nele, mas não vai para o banco.

## 50. Último preço como sugestão

O código de barras não traz o preço. O campo vem com o último valor pago por aquela embalagem,
e a pessoa confere antes de adicionar. Cada item mostra se o preço mudou desde então.
**Custo:** se a prateleira não for conferida, a soma usa um preço antigo. Descontos dados no
caixa e o arredondamento da balança também podem causar diferença.

## 51. Câmera ligada entre um produto e outro

Ao pôr itens no carrinho, a câmera fica em pausa, e não desligada, enquanto o preço é
conferido. Abrir de novo a cada produto seria lento e poderia repetir o pedido de permissão. O
código recém-lido só é aceito de novo depois de sair da frente da câmera, para não somar o mesmo
item sem querer.
**Custo:** a câmera gasta um pouco mais de bateria. Ela desliga ao fechar a janela ou sair do site.

## 52. Letras menores, com dois limites

O texto comum passou de 16 para 15 px, os títulos de 28 para 22 px e os totais de 28 para
22 px, com negrito mais leve. Desenhos e sombras diminuíram junto. Cores e organização são as
mesmas. Dois limites não mudam: campos têm letra de 16 px ou mais, porque abaixo disso o Safari
do iPhone aproxima a tela, e botões têm 44 px de altura ou mais, para acertar com o polegar.
**Custo:** a informação de apoio, como data e loja, fica entre 12 e 14 px, menos legível de longe.

## 53. Fotos do Open Food Facts, só da embalagem exata

**Trocado pela decisão 55.** Continua valendo só mostrar a embalagem exata.

As fotos vêm do mesmo banco aberto que já dá o nome, pelo código de barras. O site mostra só a
foto da embalagem comprada: a de outra marca ou tamanho confundiria na prateleira. Procurar foto
pelo nome foi descartado pelo mesmo motivo. A licença, CC BY-SA 3.0, pede crédito: ele fica no
rodapé da busca e, ao lado da foto do item, com link para a página do produto. As fotos
aparecem inteiras, sem edição.
**Custo:** só tem foto o produto com código já ligado e que alguém fotografou. Voluntários erram,
e a foto pode ser de uma embalagem antiga.

## 54. Fotos guardadas no aparelho, sem banco

**Trocado pela decisão 55.** A cópia no aparelho continua.

O servidor busca a foto e a entrega ao aparelho, que a guarda. Assim, a regra de segurança
continua aceitando só conteúdo do próprio site, o aparelho não fala com outro serviço e não é
preciso migrar o banco. As que faltam são baixadas uma a cada 6 segundos, para respeitar o limite
de consultas; a do produto que acabou de ser lido não espera a fila. Quem não tem foto é
procurado de novo depois de 30 dias. O serviço às vezes não responde: a foto que falha é
pulada e tentada na próxima atualização dos preços.
**Custo:** cada aparelho baixa as suas, e com muitos códigos a primeira vez leva alguns minutos.

## 55. Fotos do SI5 Global, guardadas no banco

As fotos do Open Food Facts são tiradas por voluntários e ficaram amadoras. O SI5 Global é um
catálogo brasileiro que busca pelo código de barras. A
[licença](https://global.si5.com.br/licenca/catalogo/1.0) permite guardar e exibir os dados, mas
não garante os direitos de terceiros sobre as imagens, e proíbe montar um catálogo concorrente.
O plano grátis dá 30 consultas por dia; por isso a foto fica no banco, e cada código gasta uma
consulta só, em qualquer aparelho. Quem não tem foto é procurado de novo depois de 30 dias. A
chave fica só no servidor. O nome do produto continua vindo do Open Food Facts, sem gastar
consultas.
**Custo:** depende de uma conta e de um serviço comercial, que pode mudar o plano. As fotos
ocupam espaço no banco.

## 56. Código nunca comprado aponta para tipo, marca e tamanho

O Produto continua sendo o tipo (Arroz), e o produto exato é a soma de tipo, marca e tamanho.
Quem já foi comprado segue ligado à descrição da nota (decisão 46). Quem nunca foi não tem
descrição, então o código guarda os três dados. Quando chega uma nota com a mesma marca e o mesmo
tamanho, o site passa a usar a compra. Uma tabela só para o produto exato foi descartada: ela
repetiria o que o apelido já tem e obrigaria a converter o histórico.

A marca é obrigatória aqui; sem ela, o produto novo se misturaria com as compras sem marca. Ela
também passa a ser reconhecida ao padronizar a próxima nota.
**Custo:** só entram tipos que já existem em Produtos. Se o tipo for desfeito, ou mudar de medida,
o site pergunta de novo o que é o código. Se a marca ou o tamanho da nota forem padronizados de
outro jeito, a compra não é reconhecida até corrigir um dos dois.

## 57. Lista por marca e tamanho no lugar dos botões de marca

Um botão por marca misturava o pacote de 1 kg com o de 5 kg e não tinha lugar para a foto. A lista
usa o produto exato da decisão 56, marca com tamanho, e a ordem é pelo preço comparável da última
compra. Ela é montada com as compras que o aparelho já tem, sem migração.
Ela ocupa mais altura; por isso só os três mais baratos, e o do código lido, ficam à vista. Ao ler
um código, o preço de hoje vem antes da lista.
**Custo:** o preço de uma compra antiga pode aparecer como o mais barato; a data ao lado mostra
isso.

## 58. Tipo sugerido pelas palavras, salvo só depois de conferido

Antes, o tipo só era reconhecido se o resto da descrição fosse igual ao de uma já padronizada.
Agora bastam as palavras do tipo, com abreviações, plurais e palavras cortadas. A primeira palavra
precisa ser a mesma, porque é ela que diz o que é o produto: "BISC ARROZ" e "FARINHA ARROZ" não
viram Arroz. Se dois tipos servem igualmente, nenhum é sugerido. Quando as palavras não bastam,
vale um código já ligado ao tipo com a mesma marca e o mesmo tamanho.

O palpite vem com a categoria preenchida, e antes isso bastava para salvar. Por isso ele traz uma
caixa: sem marcá-la, o item continua pendente. Um tipo errado salvo sozinho distorceria a
comparação sem aviso.
**Custo:** um toque a mais por palpite. Uma nota que não traz o tamanho não recebe sugestão se o
tipo é medido em kg ou L.

## 59. Nome, marca e categoria do SI5 guardados com a foto

A consulta da foto já trazia esses dados, e eles eram descartados. Agora ficam na mesma linha do
banco e completam, na tela Produtos, os itens com código ligado. O que está na nota vale mais; o
catálogo só preenche o que falta, e tudo passa pela conferência da decisão 58. Se uma descrição tem
códigos de marcas diferentes, o catálogo não é usado. O SI5 informa o peso sem dizer se é g ou ml;
por isso o tamanho é lido do nome.

O leitor de códigos usa o nome do SI5 só quando o Open Food Facts não conhece o produto. Ele
espera a consulta da foto, que já está a caminho, em vez de gastar outra. Isso muda a decisão 55,
em que o nome vinha sempre do Open Food Facts.
**Custo:** as fotos guardadas antes desta mudança gastam mais uma consulta, feita só quando o item
ainda não foi padronizado. As categorias do SI5 são muitas e livres: as que não são reconhecidas
ficam para a pessoa escolher.

## 60. Migração automática depois do merge

Rodar o workflow à mão a cada migração virou um passo fácil de esquecer, e até lá o site ficava
com telas fora do ar. Agora o CI chama o **Migrar banco** a cada merge na `main`, só se os testes
passarem no mesmo código. Quando não há migração pendente, o Alembic não altera nada. Rodar sempre,
e não só quando a pasta `migrations/` muda, também recupera uma migração que tenha falhado antes.

As migrações pendentes rodam em uma única transação: se uma falhar, o banco fica como estava. O
workflow manual continua existindo para a primeira instalação e para tentar de novo.
**Custo:** o ato consciente passa a ser o merge. Um Pull Request com migração que apague ou
transforme dados precisa dizer isso com destaque na descrição. O site ainda pode ficar cerca de
2 minutos à frente do banco.

## 61. Preço unitário da nota no lugar da divisão do total

O preço por kg era o total dividido pelo peso. O total da nota é arredondado em centavos, então
duas compras a R$ 2,99/kg davam valores como 2,987 e 2,991, e o gráfico, que se ajusta à maior e à
menor compra, desenhava uma subida. Agora vale o preço unitário da nota sempre que ele bate com o
total, com um centavo de tolerância; se não bate, o total continua decidindo. O gráfico e o menor
preço também comparam o valor em centavos, como aparece na tela.
**Custo:** a tela **Meses** continua com o preço médio, que é o gasto dividido pela quantidade, e
pode diferir em um centavo.

## 62. A página recarrega quando chega uma versão nova

O site abre com os arquivos do aparelho (decisão 37) e baixa a versão nova em seguida. Aberto pelo
ícone, ele fica na memória, então a tela antiga podia durar dias, já com preços novos. Agora a
busca recarrega quando a versão nova assume. Se há uma janela aberta ou algo digitado, espera a
próxima troca de tela ou de aplicativo. O carrinho e o item aberto não se perdem.
**Custo:** a tela pode piscar uma vez depois de cada atualização do site.

## 63. Total pago da nota digitada

No cupom, "Valor total" vem antes do desconto e "Valor a pagar", depois. Se o total informado é
igual à soma dos itens e há desconto, o site o abate, como já fazia ao ler o resumo do portal. Vale
ao digitar e ao corrigir. Uma nota do portal não muda, porque lá o total lido é o pago.
