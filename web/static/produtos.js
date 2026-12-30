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

// Códigos ligados antes de o site guardar o nome do produto. A resposta fica no banco; a
// página não troca nada sozinha, para não apagar o que está sendo digitado.
async function buscarFichas() {
  const linhas = document.querySelectorAll("[data-sem-ficha]");
  for (const codigo of [...linhas].flatMap((li) => li.dataset.semFicha.split(" "))) {
    try {
      const foto = await fetch(`/fotos/${codigo}`);
      // Sem foto (404), o nome ainda pode ter vindo.
      if (foto.redirected || !(foto.ok || foto.status === 404)) return;
      const { produto } = await (await fetch(`/fichas/${codigo}`)).json();
      if (!produto) continue;
      document.getElementById("ha-fichas").hidden = false;
    } catch {
      return; // sem internet: fica para a próxima visita
    }
  }
}
buscarFichas();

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
