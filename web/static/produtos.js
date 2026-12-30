import { normalizar } from "./busca.js";
import { trocarIlustracao } from "./desenhos.js";

// Ao escolher um produto que já existe, preenche a categoria dele.
const produtos = new Map(
  [...document.querySelectorAll("#nomes option")].map((opcao) => [
    opcao.value.toLowerCase(),
    opcao.dataset.categoria,
  ]),
);

for (const campo of document.querySelectorAll("[name=produto]")) {
  campo.addEventListener("change", () => {
    const categoria = produtos.get(campo.value.trim().toLowerCase());
    if (categoria) {
      const escolha = campo.closest("fieldset").querySelector("[name=categoria]");
      escolha.value = categoria;
      escolha.dispatchEvent(new Event("change"));
    }
  });
}

for (const escolha of document.querySelectorAll("[name=categoria]")) {
  escolha.addEventListener("change", () => {
    trocarIlustracao(escolha.closest("fieldset").querySelector(".ilustra"), escolha.value);
  });
}

// Quem corrige um palpite já conferiu o item.
for (const caixa of document.querySelectorAll("[name=conferido]")) {
  const linha = caixa.closest("fieldset");
  linha.addEventListener("change", ({ target }) => {
    if (target !== caixa) caixa.checked = true;
  });
}

// Catálogo: texto e categoria valem juntos.
const filtro = document.getElementById("filtro");
const botoes = [...document.querySelectorAll(".filtros button")];
const cartoes = [...document.querySelectorAll(".catalogo > li")].map((cartao) => ({
  cartao,
  texto: normalizar(cartao.textContent),
}));
let categoria = "";

function filtrar() {
  const termos = normalizar(filtro.value).split(" ");
  let achados = 0;
  for (const { cartao, texto } of cartoes) {
    const serve =
      (!categoria || cartao.dataset.categoria === categoria) &&
      termos.every((termo) => texto.includes(termo));
    cartao.hidden = !serve;
    achados += serve;
  }
  document.getElementById("nada").hidden = achados > 0;
}

filtro?.addEventListener("input", filtrar);
for (const botao of botoes) {
  botao.addEventListener("click", () => {
    categoria = botao.dataset.categoria;
    for (const outro of botoes) {
      outro.setAttribute("aria-pressed", String(outro === botao));
    }
    filtrar();
  });
}
