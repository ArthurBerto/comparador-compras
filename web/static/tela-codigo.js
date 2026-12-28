// Janela do código de barras: lê pela câmera e, se o código é novo, pergunta qual é o
// produto.
import { dataCurta, filtrar, medida, reais } from "./busca.js";
import { ligarCamera } from "./camera.js";
import { lerCodigo, listarLinhas, sugerir } from "./codigo.js";
import { criarIlustracao } from "./desenhos.js";

const LIMITE = 30;
const ESPERA = 8_000; // pelo nome do produto
const $ = (id) => document.getElementById(id);
const janela = $("leitor");

let pagina = null; // { itens(), conhece(codigo), abrir(codigo), ligar(codigo, linha) }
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

function abrirJanela(parte) {
  $("leitura").hidden = parte !== "leitura";
  $("escolha").hidden = parte !== "escolha";
  $("leitor-titulo").textContent =
    parte === "leitura" ? "Ler código de barras" : "Qual é este produto?";
  if (!janela.open) janela.showModal();
}

const DICA = "Aponte para o código de barras, a um palmo de distância.";

export function abrirLeitor() {
  codigo = null;
  $("codigo-digitado").value = "";
  $("leitura-situacao").textContent = "Abrindo a câmera…";
  $("visor").hidden = false;
  abrirJanela("leitura");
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
    $("leitura-situacao").textContent = lido.erro; // a câmera continua lendo
    return;
  }
  pararCamera();
  if (pagina.conhece(lido.codigo)) {
    janela.close();
    pagina.abrir(lido.codigo);
  } else {
    escolher(lido.codigo);
  }
}

export async function escolher(novo) {
  codigo = novo;
  sugestoes = null;
  $("busca-da-escolha").value = "";
  $("escolha-codigo").textContent = `Código ${novo}`;
  $("escolha-nome").textContent = "Consultando o nome do produto…";
  $("escolha-fonte").hidden = true;
  mostrarLinhas();
  abrirJanela("escolha");

  let achadas = [];
  let nome = "Produto não encontrado no banco aberto. Escolha na lista.";
  let fonte = false;
  try {
    const resposta = await fetch(`/codigos/${novo}`, {
      signal: AbortSignal.timeout(ESPERA),
    });
    if (resposta.redirected || !resposta.ok) throw new Error();
    const { produto } = await resposta.json();
    if (produto) {
      nome = [produto.nome, produto.marca, produto.tamanho].filter(Boolean).join(" · ");
      achadas = sugerir(listarLinhas(pagina.itens()), produto);
      fonte = true;
    }
  } catch {
    nome = "Não deu para consultar o nome agora. Escolha na lista.";
  }
  if (codigo !== novo) return; // fechou ou leu outro enquanto esperava
  $("escolha-nome").textContent = nome;
  $("escolha-fonte").hidden = !fonte;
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
  botao.append(criarIlustracao(item.categoria), textos);
  botao.addEventListener("click", () => {
    const escolhido = codigo;
    janela.close();
    pagina.ligar(escolhido, linha);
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

$("abrir-leitor").addEventListener("click", abrirLeitor);
$("fechar-leitor").addEventListener("click", () => janela.close());
// Também dispara com a tecla Esc. A luz da câmera apaga aqui.
janela.addEventListener("close", () => {
  pararCamera();
  codigo = null;
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden && camera) janela.close();
});
$("digitar-codigo").addEventListener("submit", (evento) => {
  evento.preventDefault();
  receber($("codigo-digitado").value);
});
$("busca-da-escolha").addEventListener("input", mostrarLinhas);
