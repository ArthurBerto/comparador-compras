// Janela do código de barras: lê pela câmera e, se o código é novo, pergunta qual é o
// produto. Serve para consultar um item ou para pôr vários no carrinho, um após o outro.
import { MENORES, dataCurta, filtrar, medida, normalizar, reais, separarMedida } from "./busca.js";
import { ligarCamera } from "./camera.js";
import { lerCodigo, lerTamanho, listarLinhas, sugerir } from "./codigo.js";
import { criarIlustracao } from "./desenhos.js";
import { baixarFoto, codigosDaCompra, mostrarFoto } from "./fotos.js";
import { escolherMedidas, lerNumero, precoPor } from "./preco.js";

const LIMITE = 30;
const ESPERA = 8_000; // pelo nome do produto
const $ = (id) => document.getElementById(id);
const janela = $("leitor");
const PARTES = ["leitura", "escolha", "tipos", "exato", "adicao"];

// { itens(), conhece(codigo), abrir(codigo), ligar(codigo, ligacao) } e, para o carrinho,
// { noCarrinho(codigo), adicionar({ codigo, linha, nome }), resumo() }
let pagina = null;
let paraCarrinho = false;
let lendo = false; // a janela foi aberta pela câmera, e não por um botão do carrinho
let nomeConsultado = "";
let consultado = null; // o que o catálogo respondeu
let tipo = null; // o item escolhido para um produto nunca comprado
let camera = null;
let codigo = null; // o que espera uma escolha
let sugestoes = null; // null enquanto o nome é consultado

export function prepararLeitor(dados) {
  pagina = dados;
}

function pararCamera() {
  camera?.parar();
  camera = null;
}

export function abrirJanela(parte, titulo) {
  for (const outra of PARTES) $(outra).hidden = outra !== parte;
  $("leitor-titulo").textContent = titulo;
  if (!janela.open) janela.showModal();
  janela.scrollTo(0, 0);
}

// Depois de um item, volta à câmera se ela estava em uso.
export function seguir(aviso) {
  if (lendo) abrirLeitor({ carrinho: true, aviso });
  else janela.close();
}

const DICA = "Aponte para o código de barras, a um palmo de distância.";

export function abrirLeitor({ carrinho = false, aviso = "" } = {}) {
  codigo = null;
  lendo = true;
  paraCarrinho = carrinho;
  $("codigo-digitado").value = "";
  $("leitura-aviso").textContent = aviso;
  $("leitura-total").textContent = carrinho ? pagina.resumo() : "";
  $("sem-codigo").hidden = !carrinho;
  $("visor").hidden = false;
  abrirJanela("leitura", carrinho ? "Adicionar ao carrinho" : "Ler código de barras");
  if (camera?.continuar()) {
    $("leitura-situacao").textContent = DICA;
    return;
  }
  $("leitura-situacao").textContent = "Abrindo a câmera…";
  pararCamera();
  const atual = ligarCamera($("visor"), receber);
  camera = atual;
  $("visor").onplaying = () => ($("leitura-situacao").textContent = DICA);
  atual.pronta.catch((erro) => {
    if (camera !== atual) return; // a janela já foi fechada
    pararCamera();
    $("visor").hidden = true;
    const motivo =
      erro.name === "NotAllowedError"
        ? "A câmera está bloqueada. Permita o uso dela para este site."
        : "Não consegui abrir a câmera. Feche e tente de novo.";
    $("leitura-situacao").textContent = motivo;
  });
}

function receber(texto) {
  const lido = lerCodigo(texto);
  if (lido.erro) {
    // A câmera continua lendo.
    $("leitura-situacao").textContent =
      paraCarrinho && lido.daLoja
        ? "Esta etiqueta é da própria loja. Use Adicionar sem código."
        : lido.erro;
    return;
  }
  if (paraCarrinho) camera?.pausar();
  else pararCamera();
  if (paraCarrinho && pagina.noCarrinho(lido.codigo)) {
    pagina.adicionar({ codigo: lido.codigo });
  } else if (!paraCarrinho && pagina.conhece(lido.codigo)) {
    janela.close();
    pagina.abrir(lido.codigo);
  } else {
    escolher(lido.codigo);
  }
}

async function consultarNome(endereco) {
  const resposta = await fetch(endereco, { signal: AbortSignal.timeout(ESPERA) });
  if (resposta.redirected || !resposta.ok) throw new Error();
  return (await resposta.json()).produto;
}

// Sem código, só escolhe na lista o que vai para o carrinho.
export async function escolher(novo, { carrinho = paraCarrinho } = {}) {
  codigo = novo;
  paraCarrinho = carrinho;
  sugestoes = novo ? null : [];
  nomeConsultado = "";
  consultado = null;
  $("busca-da-escolha").value = "";
  $("escolha-produto").hidden = !novo;
  $("escolha-dica").textContent = !novo
    ? "Procure nas suas compras ou adicione um produto novo."
    : carrinho
      ? "Toque no item para ligar o código a ele. Só é preciso uma vez."
      : "Toque no item para ligar o código a ele. Só é preciso uma vez.";
  $("produto-novo").hidden = !carrinho && !novo;
  $("escolha-codigo").textContent = `Código ${novo}`;
  $("escolha-nome").textContent = "Consultando o nome do produto…";
  $("escolha-fonte").hidden = true;
  $("escolha-si5").hidden = true;
  mostrarFoto(document.querySelector("#escolha-produto .ilustra"), [novo]);
  mostrarLinhas();
  abrirJanela("escolha", novo ? "Qual é este produto?" : "Adicionar sem código");
  if (!novo) return;
  const foto = baixarFoto(novo); // aparece quando chegar

  let achadas = [];
  let nome = "Produto não encontrado nos catálogos. Escolha na lista.";
  let produto = null;
  let fonte = "escolha-fonte";
  try {
    produto = await consultarNome(`/codigos/${novo}`);
  } catch {
    nome = "Não deu para consultar o nome agora. Escolha na lista.";
  }
  if (!produto && codigo === novo) {
    // O nome do SI5 vem na mesma consulta da foto, que já está a caminho.
    fonte = "escolha-si5";
    await Promise.race([foto, new Promise((seguir) => setTimeout(seguir, ESPERA))]);
    produto = await consultarNome(`/fichas/${novo}`).catch(() => null);
  }
  if (produto) {
    const partes = [produto.nome, produto.marca, produto.tamanho].filter(Boolean);
    nome = partes.join(" · ") || "Produto sem nome no banco aberto.";
    if (codigo === novo) {
      nomeConsultado = partes.join(" ");
      consultado = produto;
    }
    achadas = sugerir(listarLinhas(pagina.itens()), produto);
  }
  if (codigo !== novo) return; // fechou ou leu outro enquanto esperava
  $("escolha-nome").textContent = nome;
  if (produto) $(fonte).hidden = false;
  sugestoes = achadas;
  mostrarLinhas();
}

function criarOpcao(linha) {
  const { item, compra } = linha;
  const botao = document.createElement("button");
  botao.type = "button";
  const textos = document.createElement("span");
  const nome = document.createElement("strong");
  nome.textContent = linha.nome;
  const detalhe = document.createElement("span");
  detalhe.className = "suave";
  detalhe.textContent = [compra.descricao, medida(compra.embalagem, item.unidade)].join(
    " · ",
  );
  const pago = document.createElement("span");
  pago.className = "suave";
  pago.textContent = `${reais(compra.pago)} em ${dataCurta(compra.data)}`;
  textos.append(nome, detalhe, pago);
  const desenho = criarIlustracao(item.categoria);
  botao.append(desenho, textos);
  mostrarFoto(desenho, codigosDaCompra(item, compra));
  botao.addEventListener("click", () => {
    const escolhido = codigo;
    if (escolhido) pagina.ligar(escolhido, [compra.descricao, compra.vendido]);
    if (paraCarrinho) {
      pagina.adicionar({ codigo: escolhido, linha });
    } else {
      janela.close();
      pagina.abrir(escolhido);
    }
  });
  const opcao = document.createElement("li");
  opcao.append(botao);
  return opcao;
}

function mostrarLinhas() {
  const digitado = $("busca-da-escolha").value.trim();
  // Enquanto consulta, a lista espera: se as sugestões entrassem depois, empurrariam o
  // item sob o dedo. Quem não quiser esperar pode digitar.
  const esperando = !sugestoes && !digitado;
  const primeiras = digitado || !sugestoes ? [] : sugestoes;
  const outras = esperando
    ? []
    : filtrar(listarLinhas(pagina.itens()), digitado).filter(
        (linha) =>
          !primeiras.some(
            ({ compra }) =>
              compra.descricao === linha.compra.descricao &&
              compra.vendido === linha.compra.vendido,
          ),
      );
  $("sugestoes").replaceChildren(...primeiras.map(criarOpcao));
  $("titulo-sugestoes").hidden = !primeiras.length;
  $("outras").replaceChildren(...outras.slice(0, LIMITE).map(criarOpcao));
  $("titulo-outras").hidden = esperando;
  $("titulo-outras").textContent = outras.length
    ? primeiras.length
      ? "Ou escolha outro"
      : "Itens que você já comprou"
    : "Nada encontrado nas suas compras.";
  $("ha-mais").hidden = outras.length <= LIMITE;
}

$("abrir-leitor").addEventListener("click", () => abrirLeitor());
$("sem-codigo").addEventListener("click", () => {
  camera?.pausar();
  escolher(null);
});

// Um produto nunca comprado entra em um tipo, para ser comparado com o que já foi pago.
const soSomar = () => {
  const nome = $("busca-da-escolha").value.trim() || nomeConsultado;
  pagina.adicionar({ codigo, nome });
};

function escolherTipo() {
  $("busca-do-tipo").value = "";
  $("tipos-nome").textContent = nomeConsultado;
  $("so-somar").hidden = !paraCarrinho;
  mostrarTipos();
  abrirJanela("tipos", "Que tipo de produto é?");
}

function mostrarTipos() {
  const digitado = $("busca-do-tipo").value.trim();
  const todos = pagina.itens().filter(({ padronizado }) => padronizado);
  // Sem nada digitado, os mais parecidos com o nome consultado vêm primeiro.
  const parecidos =
    consultado && !digitado ? sugerir(listarLinhas(todos), consultado, 10) : [];
  const tipos = new Set([
    ...parecidos.map(({ item }) => item),
    ...filtrar(todos, digitado),
  ]);
  $("lista-de-tipos").replaceChildren(...[...tipos].slice(0, LIMITE).map(criarTipo));
  $("sem-tipos").hidden = tipos.size > 0;
}

function criarTipo(item) {
  const botao = document.createElement("button");
  botao.type = "button";
  const textos = document.createElement("span");
  const nome = document.createElement("strong");
  nome.textContent = item.nome;
  const pago = document.createElement("span");
  pago.className = "suave";
  const [{ preco, data }] = item.compras;
  const { base } = escolherMedidas(item.compras, item.unidade);
  pago.textContent = `${precoPor(preco, base, item.unidade)} em ${dataCurta(data)}`;
  textos.append(nome, pago);
  // Sem foto: ela seria a de uma marca, e aqui se escolhe o tipo.
  botao.append(criarIlustracao(item.categoria), textos);
  botao.addEventListener("click", () => abrirExato(item));
  const opcao = document.createElement("li");
  opcao.append(botao);
  return opcao;
}

const marcasConhecidas = () => [
  ...new Set(pagina.itens().flatMap(({ compras }) => compras.map(({ marca }) => marca))),
].filter(Boolean);

function abrirExato(item) {
  tipo = item;
  $("exato-tipo").textContent = item.nome;
  // O banco aberto pode trazer várias marcas: "Vale, Vale Alimentos".
  $("exato-marca").value = consultado?.marca.split(",")[0].trim() ?? "";
  $("marcas-conhecidas").replaceChildren(
    ...marcasConhecidas().map((marca) => new Option(marca, marca)),
  );
  const lido =
    consultado && (lerTamanho(consultado.tamanho) ?? lerTamanho(consultado.nome));
  const [numero, unidade] =
    lido?.unidade === item.unidade
      ? separarMedida(lido.quantidade, item.unidade)
      : ["", item.unidade];
  $("exato-tamanho").value = numero;
  $("exato-medida").replaceChildren(
    ...[item.unidade, MENORES[item.unidade]]
      .filter(Boolean)
      .map((opcao) => new Option(opcao, opcao, false, opcao === unidade)),
  );
  $("exato-erro").textContent = "";
  abrirJanela("exato", "Confira marca e tamanho");
  const vazio = ["exato-marca", "exato-tamanho"].find((id) => !$(id).value);
  if (vazio) $(vazio).focus();
}

$("exato").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const digitada = $("exato-marca").value.trim();
  if (!normalizar(digitada)) {
    // Sem ela, este se misturaria com as compras sem marca.
    $("exato-erro").textContent = "Digite a marca.";
    $("exato-marca").focus();
    return;
  }
  const numero = lerNumero($("exato-tamanho").value);
  const partes = $("exato-medida").value === tipo.unidade ? 1 : 1000;
  const tamanho = Number(((numero ?? 0) / partes).toFixed(6)); // como no banco
  if (!(tamanho > 0 && tamanho < 1_000_000)) {
    $("exato-erro").textContent = "Digite quanto vem na embalagem.";
    $("exato-tamanho").focus();
    return;
  }
  const marca =
    marcasConhecidas().find((m) => normalizar(m) === normalizar(digitada)) ?? digitada;
  const escolhido = codigo;
  pagina.ligar(escolhido, [tipo.id, marca, tamanho]);
  if (paraCarrinho) {
    pagina.adicionar({ codigo: escolhido });
  } else {
    janela.close();
    pagina.abrir(escolhido);
  }
});
$("produto-novo").addEventListener("click", () => (codigo ? escolherTipo() : soSomar()));
$("so-somar").addEventListener("click", soSomar);
$("trocar-tipo").addEventListener("click", escolherTipo);
$("busca-do-tipo").addEventListener("input", mostrarTipos);
$("fechar-leitor").addEventListener("click", () => janela.close());
// Também dispara com a tecla Esc. A luz da câmera apaga aqui.
janela.addEventListener("close", () => {
  pararCamera();
  codigo = null;
  lendo = false;
});
document.addEventListener("visibilitychange", () => {
  if (!document.hidden || !camera) return;
  // Quem saiu no meio de um item não perde o que digitou: só a câmera apaga.
  if ($("leitura").hidden) pararCamera();
  else janela.close();
});
$("digitar-codigo").addEventListener("submit", (evento) => {
  evento.preventDefault();
  receber($("codigo-digitado").value);
});
$("busca-da-escolha").addEventListener("input", mostrarLinhas);
