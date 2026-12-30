import { dataCurta, filtrar, medida, normalizar, reais } from "./busca.js";
import { acharLinha } from "./codigo.js";
import {
  apagarPendentes,
  enviar,
  enviarPendentes,
  esquecerConfirmados,
  guardarPendente,
  lerPendentes,
} from "./codigos-pendentes.js";
import { criarLinha } from "./carrinho.js";
import { apagarCopia, guardarCopia, lerCopia } from "./copia.js";
import { criarIlustracao, trocarIlustracao } from "./desenhos.js";
import {
  apagarFotos,
  baixarFoto,
  baixarFotos,
  codigosDaCompra,
  mostrarFoto,
  usarLigacoes,
} from "./fotos.js";
import { escolherMedidas, mesmoTamanho, outrosExatos, precoPor } from "./preco.js";
import {
  adicionarAoCarrinho,
  apagarCarrinho,
  estaNoCarrinho,
  resumirCarrinho,
} from "./tela-carrinho.js";
import { escolher, prepararLeitor } from "./tela-codigo.js";
import { itemNaTela, mostrarItem } from "./tela-item.js";

const LIMITE = 50; // cartões na tela; acima disso, é melhor digitar mais
const $ = (id) => document.getElementById(id);
const campo = $("busca");
let itens = null;
let recebido = null; // texto da lista na tela, para saber se algo mudou
let atualizando = false;
let atualizadoEm = 0;
let rolagem = 0; // posição da lista, para retomá-la ao voltar
let veioDaLista = false;
let entrouNoCarrinho = false; // por um toque aqui, então dá para voltar
let categoria = null; // null mostra todas
let codigos = {}; // código de barras: a ligação, como em acharLinha()
let lido = null; // código que abriu o item na tela

const CARRINHO = "#carrinho";
const endereco = (item) => `#${encodeURIComponent(item.id)}`;

// textContent, e não innerHTML: um texto da nota nunca é tratado como código.
function criarCartao(item) {
  const cartao = $("modelo").content.cloneNode(true);
  const escrever = (classe, texto) => {
    cartao.querySelector(`.${classe}`).textContent = texto;
  };
  const { data, loja, preco, pago, embalagem } = item.compras[0];
  escrever("nome", item.nome);
  trocarIlustracao(cartao.querySelector(".ilustra"), item.categoria);
  mostrarFoto(cartao.querySelector(".ilustra"), codigosDaCompra(item, item.compras[0]));
  cartao.querySelector(".nome").href = endereco(item);
  if (item.padronizado) escrever("descricao", item.descricoes[0]);
  escrever("compra", `${dataCurta(data)} · ${loja}`);
  // Em destaque, o preço da prateleira; embaixo, o que serve para comparar tamanhos.
  if (embalagem === 1) {
    escrever("preco", precoPor(preco, 1, item.unidade));
  } else {
    const { base } = escolherMedidas(item.compras, item.unidade);
    escrever("preco", reais(pago));
    escrever("tamanho", medida(embalagem, item.unidade));
    if (!mesmoTamanho(embalagem, base)) {
      escrever("comparavel", precoPor(preco, base, item.unidade));
    }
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
  // Ao digitar, a busca vale para tudo: as categorias saem da tela.
  const lista =
    categoria === null || normalizar(campo.value)
      ? itens
      : itens.filter((item) => (item.categoria ?? "") === categoria);
  const achados = filtrar(lista, campo.value);
  $("situacao").textContent = descrever(achados.length);
  $("resultados").replaceChildren(...achados.slice(0, LIMITE).map(criarCartao));
  marcarAberto();
}

function mostrarCategorias() {
  const nomes = [...new Set(itens.map((item) => item.categoria ?? ""))];
  // Sem categoria fica por último.
  nomes.sort((a, b) => !a - !b || a.localeCompare(b, "pt-BR"));
  if (!nomes.includes(categoria)) categoria = null;
  const criar = (valor, rotulo, desenho) => {
    const botao = document.createElement("button");
    botao.type = "button";
    botao.setAttribute("aria-pressed", String(valor === categoria));
    botao.append(criarIlustracao(desenho), rotulo);
    botao.addEventListener("click", () => {
      categoria = valor;
      for (const outro of $("categorias").children) {
        outro.setAttribute("aria-pressed", String(outro === botao));
      }
      mostrar();
    });
    return botao;
  };
  $("categorias").replaceChildren(
    criar(null, "Todos", "todos"),
    ...nomes.map((nome) => criar(nome, nome || "Sem categoria", nome)),
  );
  $("categorias").hidden = nomes.length < 2;
}

// No computador, destaca na lista o item que está aberto ao lado.
function marcarAberto() {
  for (const link of document.querySelectorAll(".resultado .nome")) {
    if (link.hash === location.hash) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
}

function usar(texto) {
  if (texto === recebido) return;
  const primeiraVez = !itens;
  const dados = JSON.parse(texto);
  itens = dados.itens;
  codigos = { ...dados.codigos, ...lerPendentes() };
  usarLigacoes(codigos);
  recebido = texto;
  mostrarCategorias();
  mostrar();
  // Não troca o item aberto enquanto o preço de hoje está sendo digitado.
  if (primeiraVez || !$("preco-hoje").value) navegar({ manterRolagem: !primeiraVez });
}

const momento = (instante) =>
  new Date(instante).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });

// Sempre ocupa uma linha, para a lista não pular sob o dedo.
function avisar(texto) {
  $("atualizacao").textContent = texto;
}

const LIMITE_DE_ESPERA = 20_000; // com sinal fraco, melhor avisar do que esperar

// Mostra na hora os preços salvos no aparelho e busca os novos em seguida.
async function carregar() {
  if (atualizando) return;
  atualizando = true;
  $("tentar").hidden = true;
  const copia = await lerCopia();
  if (copia && !itens) usar(copia.texto);
  const salvaEm = atualizadoEm || copia?.salvaEm;
  if (itens) avisar(`Preços de ${momento(salvaEm)}. Atualizando…`);
  else $("situacao").textContent = "Carregando preços…";
  try {
    await enviarPendentes();
    const resposta = await fetch("/precos.json", {
      signal: AbortSignal.timeout(LIMITE_DE_ESPERA),
    });
    if (resposta.redirected) return location.assign("/entrar"); // acesso vencido
    const texto = await resposta.text();
    if (!resposta.ok) throw new Error(JSON.parse(texto).erro);
    esquecerConfirmados(JSON.parse(texto).codigos);
    usar(texto);
    atualizadoEm = Date.now();
    avisar("Preços atualizados.");
    baixarFotos();
    await guardarCopia(texto);
  } catch (erro) {
    // Sem internet, fetch lança TypeError, com uma mensagem em inglês; uma resposta
    // que não é JSON lança SyntaxError.
    const conhecido = erro.constructor === Error && erro.message;
    if (itens) {
      const motivo = conhecido || "Sem internet ou sinal fraco.";
      avisar(`${motivo} Preços de ${momento(salvaEm)}.`);
    } else {
      $("situacao").textContent =
        conhecido || "Não foi possível carregar os preços. Confira a internet.";
    }
    $("tentar").className = itens ? "link" : ""; // discreto se já há preços na tela
    $("tentar").hidden = false;
  } finally {
    atualizando = false;
  }
}

// O item aberto fica no endereço (#...), então o "voltar" do celular funciona.
function navegar({ manterRolagem = false } = {}) {
  // O carrinho abre mesmo sem a lista de preços.
  const noCarrinho = location.hash === CARRINHO;
  if (!itens && !noCarrinho) {
    document.body.classList.remove("com-item");
    $("painel-carrinho").hidden = true;
    $("barra-carrinho").hidden = false;
    return;
  }
  const item = itens?.find((candidato) => endereco(candidato) === location.hash);
  document.body.classList.toggle("com-item", Boolean(item) || noCarrinho);
  $("painel-item").hidden = !item;
  $("painel-carrinho").hidden = !noCarrinho;
  $("barra-carrinho").hidden = noCarrinho;
  marcarAberto();
  if (noCarrinho) {
    if (manterRolagem) return;
    scrollTo(0, 0);
    $("carrinho-titulo").focus({ preventScroll: true });
    return;
  }
  entrouNoCarrinho = false;
  if (item) {
    const linha = lido && acharLinha(itens, codigos[lido]);
    mostrarItem(item, linha?.item === item ? linha.compra : undefined);
    if (manterRolagem) return;
    scrollTo(0, 0);
    $("item-nome").focus({ preventScroll: true });
  } else if (!manterRolagem) {
    veioDaLista = false;
    scrollTo(0, rolagem);
  }
}

function sairDaLista() {
  // No computador a lista continua visível: trocar de item não muda a posição salva.
  if (!document.body.classList.contains("com-item")) rolagem = scrollY;
  veioDaLista = true;
}

function abrirPeloCodigo(codigo) {
  lido = codigo;
  baixarFoto(codigo);
  $("lida-aviso").textContent = "";
  const destino = endereco(acharLinha(itens, codigos[codigo]).item);
  if (location.hash === destino) return navegar();
  sairDaLista();
  location.hash = destino;
}

// Vale na hora neste aparelho. O envio ao site vem depois e pode esperar o sinal.
async function ligarCodigo(codigo, ligacao) {
  codigos[codigo] = ligacao;
  mostrar(); // a foto já pode aparecer na lista
  guardarPendente(codigo, ligacao);
  const erro = await enviar(codigo, ligacao);
  if (lido !== codigo) return;
  $("lida-aviso").textContent = erro
    ? `${erro} O código ainda não foi salvo no site.`
    : "Código salvo. Na próxima vez, abre direto.";
}

prepararLeitor({
  itens: () => itens ?? [],
  conhece: (codigo) => Boolean(itens && acharLinha(itens, codigos[codigo])),
  abrir: abrirPeloCodigo,
  ligar: ligarCodigo,
  noCarrinho: (codigo) =>
    Boolean(itens && acharLinha(itens, codigos[codigo])) || estaNoCarrinho(codigo),
  adicionar({ codigo, linha, nome }) {
    if (codigo) baixarFoto(codigo);
    const achada = linha ?? (itens && acharLinha(itens, codigos[codigo]));
    adicionarAoCarrinho({ codigo, ...(achada ? criarLinha(achada) : { nome }) });
  },
  resumo: resumirCarrinho,
});
$("lida-trocar").addEventListener("click", () => escolher(lido, { carrinho: false }));

$("item-ao-carrinho").addEventListener("click", () => {
  const { item, compra, preco, outroTamanho } = itemNaTela();
  const nome = [item.nome, compra.marca].filter(Boolean).join(" ");
  const linha = criarLinha({ item, compra, nome });
  if (outroTamanho && !linha.porPeso) {
    // Outra embalagem: o último preço não serve de sugestão.
    const detalhe = medida(outroTamanho, item.unidade);
    const outras = outrosExatos(item.compras);
    const vazios = { ligacao: null, anterior: null, preco: null };
    Object.assign(linha, { detalhe, tamanho: outroTamanho, outras, ...vazios });
  }
  adicionarAoCarrinho({ ...linha, digitado: preco });
});
$("barra-carrinho").addEventListener("click", () => {
  if (!document.body.classList.contains("com-item")) rolagem = scrollY;
  entrouNoCarrinho = true;
});
$("sair-do-carrinho").addEventListener("click", (evento) => {
  evento.preventDefault();
  if (entrouNoCarrinho) history.back();
  else location.hash = "";
});

$("resultados").addEventListener("click", (evento) => {
  if (!evento.target.closest("a")) return;
  lido = null;
  sairDaLista();
});
$("voltar").addEventListener("click", (evento) => {
  evento.preventDefault();
  if (veioDaLista) history.back();
  else location.hash = "";
});
addEventListener("hashchange", () => navegar());
campo.addEventListener("input", mostrar);
// O botão "buscar" do teclado só o fecha, para liberar a tela.
campo.addEventListener("keydown", (evento) => {
  if (evento.key === "Enter") campo.blur();
});
$("tentar").addEventListener("click", carregar);
$("sair").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  await apagarCopia();
  await apagarFotos();
  apagarPendentes();
  apagarCarrinho();
  evento.target.submit();
});

// Aberto pelo ícone, o site fica na memória: ao voltar para ele, busca preços novos.
const UM_MINUTO = 60_000;
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && Date.now() - atualizadoEm > UM_MINUTO) {
    carregar();
    procurarVersao();
  }
});
addEventListener("online", carregar);

if (location.hash === CARRINHO) navegar();
carregar();

// Sem isto, só não abre offline. O update() evita que o navegador adie a versão nova.
function procurarVersao() {
  navigator.serviceWorker
    ?.register("/sw.js")
    .then((registro) => registro.update())
    .catch(() => {});
}

// A página abre com os arquivos do aparelho, e a versão nova chega depois. Sem recarregar, a
// tela antiga continuaria aqui, lendo preços novos.
let versaoNova = false;
function trocarVersao() {
  const ocupado =
    document.querySelector("dialog[open]") || $("preco-hoje").value || campo.value;
  if (versaoNova && !ocupado) location.reload();
}
// Na primeira visita não há versão antiga para trocar.
if (navigator.serviceWorker?.controller) {
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    versaoNova = true;
    trocarVersao();
  });
  // Se havia algo digitado, espera a próxima pausa.
  document.addEventListener("visibilitychange", trocarVersao);
  addEventListener("hashchange", trocarVersao);
}
procurarVersao();
