import { reais } from "./busca.js";
import { fechar, lerItens, totalDoItem } from "./itens-digitados.js";

const RASCUNHO = "nota-digitada";
const CAMPOS = ["loja_nome", "loja_tipo", "data", "valor_total", "desconto", "chave"];
const DO_ITEM = ["descricao", "quantidade", "unidade", "preco_unitario", "valor_total"];
const $ = (id) => document.getElementById(id);
const dados = document.querySelector(".dados-da-nota");
const campo = (lugar, nome) => lugar.querySelector(`[name=${nome}]`);
const ler = (lugar, nomes) =>
  Object.fromEntries(nomes.map((nome) => [nome, campo(lugar, nome).value]));
const linhas = () => [...$("itens").children];
const lerLinhas = () => linhas().map((linha) => ler(linha, DO_ITEM));
// Uma linha que ninguém preencheu não conta.
const preenchida = (item) => item.descricao.trim() || item.quantidade || item.preco_unitario;

function escolher(lista, valor) {
  // Uma unidade diferente, vinda de uma nota antiga, entra na lista.
  if (valor && ![...lista.options].some((opcao) => opcao.value === valor)) {
    lista.add(new Option(valor));
  }
  if (valor) lista.value = valor;
}

const sugestao = (lista, valor) =>
  [...$(lista).options].find(
    (opcao) => opcao.value.toLowerCase() === valor.trim().toLowerCase(),
  );

function adicionar(item) {
  const linha = $("modelo").content.cloneNode(true).firstElementChild;
  if (item) {
    for (const nome of DO_ITEM) {
      if (nome === "unidade") escolher(campo(linha, nome), item[nome]);
      else campo(linha, nome).value = item[nome];
    }
  }
  const total = campo(linha, "valor_total");
  const calcular = () =>
    totalDoItem(campo(linha, "quantidade").value, campo(linha, "preco_unitario").value);
  // Um total corrigido à mão, por causa do arredondamento da loja, não é refeito.
  let corrigido = Boolean(total.value) && total.value !== calcular();
  total.addEventListener("input", () => (corrigido = Boolean(total.value)));
  for (const nome of ["quantidade", "preco_unitario"]) {
    campo(linha, nome).addEventListener("input", () => {
      if (!corrigido) total.value = calcular();
    });
  }
  campo(linha, "descricao").addEventListener("change", (evento) => {
    escolher(campo(linha, "unidade"), sugestao("descricoes", evento.target.value)?.dataset.unidade);
  });
  linha.querySelector(".remover").addEventListener("click", () => {
    linha.remove();
    if (!linhas().length) adicionar();
    atualizar();
  });
  $("itens").append(linha);
  return linha;
}

function atualizar() {
  const itens = lerLinhas();
  linhas().forEach((linha, i) => linha.setAttribute("aria-label", `Item ${i + 1}`));
  const nota = ler(dados, CAMPOS);
  const { soma, falta } = fechar(
    itens.map((item) => item.valor_total),
    nota.desconto,
    nota.valor_total,
  );
  const quantos = itens.filter(preenchida).length;
  const partes = [`${quantos} ${quantos === 1 ? "item" : "itens"}: ${reais(soma)}`];
  if (nota.valor_total && quantos) {
    if (!falta) partes.push("✓ Bate com o total");
    else if (falta > 0) partes.push(`Faltam ${reais(falta)} para o total`);
    else partes.push(`Passou ${reais(-falta)} do total`);
  }
  $("soma").textContent = partes.join(" · ");
  $("soma").className = partes[1]?.startsWith("✓") ? "sucesso" : "";
  try {
    localStorage.setItem(RASCUNHO, JSON.stringify({ nota, itens }));
  } catch {
    // Sem espaço ou em navegação anônima: segue sem o rascunho.
  }
}

function esquecer() {
  try {
    localStorage.removeItem(RASCUNHO);
  } catch {
    // Nada foi guardado.
  }
}

function retomar() {
  try {
    const { nota, itens } = JSON.parse(localStorage.getItem(RASCUNHO));
    for (const nome of CAMPOS) campo(dados, nome).value = nota[nome];
    itens.forEach(adicionar);
  } catch {
    // Sem rascunho, ou com um de uma versão antiga: começa em branco.
  }
  if (!linhas().length) adicionar();
  atualizar();
}

function avisar(id, texto) {
  $(id).textContent = texto;
  $(id).hidden = !texto;
}

async function enviar() {
  const nota = ler(dados, CAMPOS);
  try {
    const resposta = await fetch("/notas", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...nota, itens: lerLinhas().filter(preenchida) }),
    });
    if (resposta.redirected) return "Seu acesso venceu. Entre de novo: nada se perde.";
    // Um erro inesperado do site não vem em JSON, e não é falta de internet.
    const resultado = await resposta.json().catch(() => ({}));
    if (!resposta.ok) return resultado.erro ?? "Erro no site. O que você digitou está guardado.";
    esquecer();
    location.assign(resultado.endereco);
    return "";
  } catch {
    return "Falha no envio. Confira a internet: o que você digitou está guardado.";
  }
}

$("nota").addEventListener("input", atualizar);
$("nota").addEventListener("change", atualizar);
$("nota").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  $("salvar").disabled = true; // dois toques não salvam duas vezes
  avisar("erro", "");
  const erro = await enviar();
  avisar("erro", erro);
  $("salvar").disabled = !erro;
});
// No teclado do celular, "ir" passa ao próximo campo em vez de enviar pela metade.
$("nota").addEventListener("keydown", (evento) => {
  if (evento.key !== "Enter" || evento.target.tagName !== "INPUT") return;
  evento.preventDefault();
  const campos = [...$("nota").querySelectorAll("input, select")];
  campos[campos.indexOf(evento.target) + 1]?.focus();
});
campo(dados, "loja_nome").addEventListener("change", (evento) => {
  escolher(campo(dados, "loja_tipo"), sugestao("lojas", evento.target.value)?.dataset.tipo);
});
$("adicionar").addEventListener("click", () => {
  campo(adicionar(), "descricao").focus();
  atualizar();
});
$("colar").addEventListener("click", () => {
  try {
    const itens = lerItens($("texto").value);
    if (!itens.length) return;
    for (const linha of linhas()) if (!preenchida(ler(linha, DO_ITEM))) linha.remove();
    itens.forEach(adicionar);
    $("texto").value = "";
    $("texto").closest("details").open = false;
    avisar("aviso-do-texto", "");
    atualizar();
  } catch (erro) {
    avisar("aviso-do-texto", erro.message);
  }
});
$("limpar").addEventListener("click", () => {
  if (!confirm("Apagar tudo o que você digitou nesta nota?")) return;
  esquecer();
  $("nota").reset();
  $("itens").replaceChildren();
  adicionar();
  avisar("erro", "");
  atualizar();
});

retomar();
