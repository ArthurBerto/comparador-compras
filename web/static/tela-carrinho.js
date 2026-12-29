// Carrinho: o que está sendo comprado agora e quanto vai dar. Fica só neste aparelho, então
// funciona sem internet e continua aqui se o site for fechado no meio da compra.
import { dataCurta, reais } from "./busca.js";
import {
  acharNoCarrinho,
  contar,
  guardarLinha,
  lerCarrinho,
  mudanca,
  somar,
  tamanhoDoPreco,
  totalDaLinha,
} from "./carrinho.js";
import { trocarIlustracao } from "./desenhos.js";
import { codigosDaLinha, mostrarFoto } from "./fotos.js";
import { comVirgula } from "./itens-digitados.js";
import { compararComExato, lerNumero } from "./preco.js";
import { abrirJanela, abrirLeitor, escolher, seguir } from "./tela-codigo.js";

const CHAVE = "carrinho";
const PESO_ESTRANHO = 30; // kg: quase sempre são gramas digitados sem a vírgula
const $ = (id) => document.getElementById(id);

let carrinho = ler();
let aberta = null; // a linha no formulário
let mudando = false; // já está no carrinho, e não entrando agora

function ler() {
  try {
    return lerCarrinho(localStorage.getItem(CHAVE));
  } catch {
    return lerCarrinho(null);
  }
}

function gravar(linhas) {
  carrinho = { inicio: linhas.length ? (carrinho.inicio ?? Date.now()) : null, linhas };
  try {
    localStorage.setItem(CHAVE, JSON.stringify(carrinho));
    $("carrinho-aviso").hidden = true;
  } catch {
    $("carrinho-aviso").hidden = false;
  }
  mostrar();
}

export const apagarCarrinho = () => gravar([]);
export const estaNoCarrinho = (codigo) =>
  Boolean(acharNoCarrinho(carrinho.linhas, { codigo }));
export const resumirCarrinho = () =>
  `No carrinho: ${contar(carrinho.linhas)} · ${reais(somar(carrinho.linhas))}`;

// "0,850" para peso, como na balança; "2" para unidades.
const pesoOuQuantidade = ({ porPeso, quantidade }) =>
  quantidade.toLocaleString("pt-BR", {
    minimumFractionDigits: porPeso ? 3 : 0,
    maximumFractionDigits: 3,
    useGrouping: false,
  });

// "mesmo preço de 12/12/2026" ou "▲ R$ 0,50 a mais que em 12/12/2026".
function compararComAnterior(linha) {
  const diferenca = mudanca(linha);
  if (diferenca === null) return "";
  const quando = dataCurta(linha.anterior.data);
  if (!diferenca) return `mesmo preço de ${quando}`;
  return diferenca > 0
    ? `▲ ${reais(diferenca)} a mais que em ${quando}`
    : `▼ ${reais(-diferenca)} a menos que em ${quando}`;
}

function criarLinhaNaTela(linha) {
  const { nome, porPeso, quantidade, preco } = linha;
  const cartao = $("modelo-da-linha").content.cloneNode(true).firstElementChild;
  const parte = (classe) => cartao.querySelector(`.${classe}`);
  trocarIlustracao(parte("ilustra"), linha.categoria);
  mostrarFoto(parte("ilustra"), codigosDaLinha(linha));
  parte("nome").textContent = nome;
  parte("nome").setAttribute("aria-label", `Mudar ${nome}`);
  parte("nome").addEventListener("click", () => abrirFormulario(linha, { jaEsta: true }));
  parte("preco").textContent = reais(totalDaLinha(linha));
  const conta = porPeso
    ? `${pesoOuQuantidade(linha)} kg × ${reais(preco)}/kg`
    : quantidade > 1 && `${reais(preco)} cada`;
  parte("conta-da-linha").textContent = [conta, compararComAnterior(linha)]
    .filter(Boolean)
    .join(" · ");
  parte("contador").hidden = porPeso;
  parte("quantidade").textContent = pesoOuQuantidade(linha);
  const somarUm = (classe, passo, rotulo) => {
    parte(classe).setAttribute("aria-label", `${rotulo} ${nome}`);
    parte(classe).addEventListener("click", () => {
      gravar(guardarLinha(carrinho.linhas, { ...linha, quantidade: quantidade + passo }));
      // A lista foi refeita: devolve o foco ao mesmo botão.
      const i = carrinho.linhas.findIndex(({ id }) => id === linha.id);
      const nova = $("linhas-do-carrinho").children[i];
      nova.querySelector(`.${classe}:enabled, .mais`).focus({ preventScroll: true });
    });
  };
  somarUm("menos", -1, "Menos um:");
  somarUm("mais", 1, "Mais um:");
  parte("menos").disabled = quantidade <= 1; // para tirar, toque no nome
  return cartao;
}

function mostrar() {
  const { inicio, linhas } = carrinho;
  const total = reais(somar(linhas));
  $("barra-itens").textContent = linhas.length
    ? `Carrinho · ${contar(linhas)}`
    : "Abrir carrinho de compras";
  $("barra-total").textContent = linhas.length ? total : "";
  $("carrinho-itens").textContent = contar(linhas);
  $("carrinho-total").textContent = total;
  // Um carrinho esquecido da última compra fica evidente pela data.
  $("carrinho-inicio").textContent = inicio
    ? `Começado em ${new Date(inicio).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}`
    : "";
  $("carrinho-vazio").hidden = linhas.length > 0;
  $("carrinho-fim").hidden = !linhas.length;
  $("linhas-do-carrinho").replaceChildren(...linhas.map(criarLinhaNaTela));
}

// `nova` vem de criarLinha() ou só com { codigo, nome }, se nunca foi comprada.
export function adicionarAoCarrinho({ digitado, ...nova }) {
  const igual = acharNoCarrinho(carrinho.linhas, nova);
  if (igual) {
    const linha = { ...igual, codigo: igual.codigo ?? nova.codigo };
    linha.quantidade += 1;
    linha.preco = digitado ?? igual.preco;
    abrirFormulario(linha, { repetido: igual.quantidade });
    return;
  }
  const vazia = { categoria: null, ligacao: null, porPeso: false, quantidade: 1 };
  abrirFormulario({ ...vazia, ...nova, preco: digitado ?? nova.preco ?? null });
}

function abrirFormulario(linha, { jaEsta = false, repetido = 0 } = {}) {
  aberta = linha;
  mudando = jaEsta || repetido > 0;
  const desenho = document.querySelector(".produto-da-adicao .ilustra");
  trocarIlustracao(desenho, linha.categoria);
  mostrarFoto(desenho, codigosDaLinha(linha));
  $("adicao-produto").hidden = !linha.ligacao;
  $("adicao-nome").textContent = linha.nome;
  $("adicao-detalhe").textContent = linha.detalhe ?? "";
  $("adicao-outro-nome").hidden = Boolean(linha.ligacao);
  $("nome-novo").value = linha.nome ?? "";
  $("adicao-repetido").textContent = repetido
    ? `Já no carrinho: ${repetido}. Salve para ficar com ${linha.quantidade}.`
    : "";
  $("preco-do-item").value = linha.preco ? comVirgula(linha.preco) : "";
  $("quantidade").value = linha.quantidade ? pesoOuQuantidade(linha) : "";
  $("adicao-erro").textContent = "";
  $("confirmar").textContent = mudando ? "Salvar" : "Adicionar";
  $("cancelar").textContent = mudando ? "Não mudar" : "Não adicionar";
  $("trocar-produto").hidden = !linha.codigo || jaEsta;
  $("remover").hidden = !jaEsta;
  mostrarVenda(linha.porPeso);
  abrirJanela("adicao", jaEsta ? "Mudar item" : "Adicionar ao carrinho");
  // Com tudo preenchido, basta tocar em Adicionar: o teclado só abre se faltar algo.
  if (!linha.preco) $("preco-do-item").focus();
  else if (!linha.quantidade) $("quantidade").focus();
  else $("confirmar").focus();
}

function mostrarVenda(porPeso) {
  aberta = { ...aberta, porPeso };
  $("por-unidade").setAttribute("aria-pressed", String(!porPeso));
  $("por-peso").setAttribute("aria-pressed", String(porPeso));
  $("rotulo-preco").textContent = porPeso ? "Preço por kg (R$)" : "Preço (R$)";
  $("rotulo-quantidade").textContent = porPeso ? "Peso (kg)" : "Quantidade";
  $("quantidade").inputMode = porPeso ? "decimal" : "numeric";
  $("quantidade").placeholder = porPeso ? "0,000" : "1";
  $("menos").hidden = porPeso;
  $("mais").hidden = porPeso;
  calcular();
}

function lerFormulario() {
  // Arredonda aos centavos: "5,999" não é preço de prateleira.
  const preco = Math.round((lerNumero($("preco-do-item").value) ?? 0) * 100) / 100;
  return { ...aberta, preco, quantidade: lerNumero($("quantidade").value) };
}

function calcular() {
  const linha = lerFormulario();
  const { preco, quantidade, porPeso, anterior } = linha;
  $("adicao-total").textContent = preco && quantidade ? reais(totalDaLinha(linha)) : "–";
  const mesmaVenda = anterior && anterior.porPeso === porPeso;
  $("adicao-anterior").textContent =
    porPeso && quantidade > PESO_ESTRANHO
      ? "Confira o peso: 850 gramas são 0,850 kg."
      : mesmaVenda && !mudanca(linha)
        ? `Você pagou ${reais(anterior.preco)}${porPeso ? "/kg" : ""} em ${dataCurta(anterior.data)}. Confira na prateleira.`
        : mesmaVenda
          ? compararComAnterior(linha)
          : porPeso
            ? "Tem etiqueta da balança? Também dá para usar Por unidade, com o total dela."
            : "";
  $("adicao-outras").replaceChildren(
    ...(linha.outras ?? []).map((outra) => {
      const texto = document.createElement("li");
      const tamanho = tamanhoDoPreco(linha);
      texto.textContent = compararComExato(outra, linha.unidade, linha.base, preco, tamanho);
      return texto;
    }),
  );
  $("menos").disabled = !(quantidade > 1);
}

$("adicao").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const linha = lerFormulario();
  const [campo, erro] = !linha.preco
    ? ["preco-do-item", "Digite o preço."]
    : !linha.quantidade
      ? ["quantidade", linha.porPeso ? "Digite o peso." : "Digite a quantidade."]
      : !linha.porPeso && !Number.isInteger(linha.quantidade)
        ? ["quantidade", "Para quantidade quebrada, escolha Por peso."]
        : [];
  if (erro) {
    $("adicao-erro").textContent = erro;
    $(campo).focus();
    return;
  }
  if (!linha.ligacao) linha.nome = $("nome-novo").value.trim() || "Item sem nome";
  linha.id ??= crypto.randomUUID();
  gravar(guardarLinha(carrinho.linhas, linha));
  seguir(`✓ ${linha.nome}: ${reais(totalDaLinha(linha))}`);
});
$("adicao").addEventListener("input", () => {
  $("adicao-erro").textContent = "";
  calcular();
});
for (const id of ["preco-do-item", "quantidade"]) {
  // Ao tocar, seleciona o número antigo: basta digitar o novo por cima.
  $(id).addEventListener("focus", (evento) => evento.target.select());
}
for (const [id, passo] of [["menos", -1], ["mais", 1]]) {
  $(id).addEventListener("click", () => {
    const atual = Math.floor(lerNumero($("quantidade").value) ?? 0);
    $("quantidade").value = Math.max(1, atual + passo);
    calcular();
  });
}
for (const [id, porPeso] of [["por-unidade", false], ["por-peso", true]]) {
  $(id).addEventListener("click", () => {
    if (aberta.porPeso === porPeso) return;
    // O número antigo não serve: 1 unidade não é 1 kg, e o preço também muda.
    const volta = aberta.anterior?.porPeso === porPeso;
    $("preco-do-item").value = volta ? comVirgula(aberta.anterior.preco) : "";
    $("quantidade").value = porPeso ? "" : "1";
    mostrarVenda(porPeso);
    $(volta ? "quantidade" : "preco-do-item").focus();
  });
}
$("cancelar").addEventListener("click", () => seguir(""));
$("trocar-produto").addEventListener("click", () =>
  escolher(aberta.codigo, { carrinho: true }),
);
$("remover").addEventListener("click", () => {
  gravar(carrinho.linhas.filter(({ id }) => id !== aberta.id));
  seguir("");
});
$("ler-para-carrinho").addEventListener("click", () => abrirLeitor({ carrinho: true }));
$("carrinho-sem-codigo").addEventListener("click", () => escolher(null, { carrinho: true }));
$("esvaziar").addEventListener("click", () => {
  if (confirm("Esvaziar o carrinho?")) apagarCarrinho();
});
// Outra aba do site mudou o carrinho.
addEventListener("storage", (evento) => {
  if (evento.key !== CHAVE) return;
  carrinho = ler();
  mostrar();
});

mostrar();
