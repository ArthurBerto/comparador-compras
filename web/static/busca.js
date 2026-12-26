// Regras da busca, sem tocar na página. Testadas em tests/busca.test.mjs.

// Sem acentos, maiúsculas ou pontuação, como normalizar() em comparador/busca.py.
export function normalizar(texto) {
  return texto
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

// Exige todos os termos, em qualquer ordem. Primeiro vêm os itens cujo nome tem
// palavras que começam com os termos; por último, os que só os contêm no meio.
export function filtrar(itens, digitado) {
  const termos = normalizar(digitado)
    .split(" ")
    .filter(Boolean)
    .map((termo) => (termo.length > 3 ? termo.replace(/s$/, "") : termo)); // plural
  if (!termos.length) return itens;

  const todosComecam = (texto) =>
    termos.every((termo) => ` ${texto}`.includes(` ${termo}`));
  const posicao = (item) => {
    if (todosComecam(normalizar(item.nome))) return 0;
    return todosComecam(item.busca) ? 1 : 2;
  };
  return itens
    .filter((item) => termos.every((termo) => item.busca.includes(termo)))
    .map((item) => [posicao(item), item])
    .sort(([a], [b]) => a - b) // mantém a ordem original nos empates
    .map(([, item]) => item);
}

const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
export const reais = (valor) => moeda.format(valor);

export const MENORES = { kg: "g", L: "ml" };

// 0,395 kg vira ["395", "g"]; 5 kg vira ["5", "kg"].
export function separarMedida(quantidade, unidade) {
  if (quantidade < 1 && MENORES[unidade]) {
    quantidade *= 1000;
    unidade = MENORES[unidade];
  }
  const numero = quantidade.toLocaleString("pt-BR", {
    maximumFractionDigits: 3,
    useGrouping: false,
  });
  return [numero, unidade];
}

export const medida = (quantidade, unidade) =>
  separarMedida(quantidade, unidade).join(" ");

// "2026-12-18" vira "18/12/2026", sem passar por fuso horário.
export const dataCurta = (iso) => iso.split("-").reverse().join("/");
