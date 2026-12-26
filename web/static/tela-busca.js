import { dataCurta, filtrar, medida, normalizar, reais } from "./busca.js";
import { mostrarItem } from "./tela-item.js";

const LIMITE = 50; // cartões na tela; acima disso, é melhor digitar mais
const $ = (id) => document.getElementById(id);
const campo = $("busca");
let itens = null;
let rolagem = 0; // posição da lista, para retomá-la ao voltar
let veioDaLista = false;

const endereco = (item) => `#${encodeURIComponent(item.id)}`;

// textContent, e não innerHTML: um texto da nota nunca é tratado como código.
function criarCartao(item) {
  const cartao = $("modelo").content.cloneNode(true);
  const escrever = (classe, texto) => {
    cartao.querySelector(`.${classe}`).textContent = texto;
  };
  const { data, loja, preco, pago, embalagem } = item.compras[0];
  escrever("nome", item.nome);
  cartao.querySelector(".nome").href = endereco(item);
  if (item.padronizado) escrever("descricao", item.descricoes[0]);
  escrever("compra", `${dataCurta(data)} · ${loja}`);
  escrever("preco", `${reais(preco)}/${item.unidade}`);
  if (embalagem !== 1) {
    escrever("pago", `${reais(pago)} por ${medida(embalagem, item.unidade)}`);
  }
  cartao.querySelector(".aviso").hidden = item.padronizado;
  return cartao;
}

function descrever(total) {
  if (!itens.length) return "Nenhuma compra salva ainda.";
  if (!total) return `Nada encontrado para “${campo.value.trim()}”.`;
  if (total > LIMITE) return `${total} itens. Mostrando ${LIMITE}: digite para filtrar.`;
  const nome = total === 1 ? "item" : "itens";
  return normalizar(campo.value)
    ? `${total} ${nome}`
    : `${total} ${nome}, do mais recente ao mais antigo`;
}

function mostrar() {
  if (!itens) return;
  const achados = filtrar(itens, campo.value);
  $("situacao").textContent = descrever(achados.length);
  $("resultados").replaceChildren(...achados.slice(0, LIMITE).map(criarCartao));
  marcarAberto();
}

// No computador, destaca na lista o item que está aberto ao lado.
function marcarAberto() {
  for (const link of document.querySelectorAll(".resultado .nome")) {
    if (link.hash === location.hash) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
}

async function carregar() {
  $("tentar").hidden = true;
  $("situacao").textContent = "Carregando preços…";
  try {
    const resposta = await fetch("/precos.json");
    if (resposta.redirected) return location.assign("/entrar"); // acesso vencido
    const dados = await resposta.json();
    if (!resposta.ok) throw new Error(dados.erro);
    itens = dados.itens;
    mostrar();
    navegar();
  } catch (erro) {
    // Sem internet, fetch lança TypeError, com uma mensagem em inglês; uma resposta
    // que não é JSON lança SyntaxError.
    const conhecido = erro.constructor === Error && erro.message;
    $("situacao").textContent =
      conhecido || "Não foi possível carregar os preços. Confira a internet.";
    $("tentar").hidden = false;
  }
}

// O item aberto fica no endereço (#...), então o "voltar" do celular funciona.
function navegar() {
  if (!itens) return;
  const item = itens.find((candidato) => endereco(candidato) === location.hash);
  document.body.classList.toggle("com-item", Boolean(item));
  $("painel-item").hidden = !item;
  marcarAberto();
  if (item) {
    mostrarItem(item);
    scrollTo(0, 0);
    $("item-nome").focus({ preventScroll: true });
  } else {
    veioDaLista = false;
    scrollTo(0, rolagem);
  }
}

$("resultados").addEventListener("click", (evento) => {
  if (!evento.target.closest("a")) return;
  // No computador a lista continua visível: trocar de item não muda a posição salva.
  if (!document.body.classList.contains("com-item")) rolagem = scrollY;
  veioDaLista = true;
});
$("voltar").addEventListener("click", (evento) => {
  evento.preventDefault();
  if (veioDaLista) history.back();
  else location.hash = "";
});
addEventListener("hashchange", navegar);
campo.addEventListener("input", mostrar);
// O botão "buscar" do teclado só o fecha, para liberar a tela.
campo.addEventListener("keydown", (evento) => {
  if (evento.key === "Enter") campo.blur();
});
$("tentar").addEventListener("click", carregar);
carregar();
