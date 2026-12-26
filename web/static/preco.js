// Contas da tela do item, sem tocar na página. Testadas em tests/preco.test.mjs.

// Aceita "5,99", "5.99" e "1.234,56". Devolve null se não for um número positivo.
export function lerNumero(texto) {
  let limpo = texto.replace(/R\$|\s/g, "");
  if (limpo.includes(",")) limpo = limpo.replaceAll(".", "").replace(",", ".");
  if (!/^(\d+\.?\d*|\.\d+)$/.test(limpo)) return null;
  return Number(limpo) || null;
}

const centavos = (valor) => Math.round(valor * 100);

// Compara pelo preço por kg, L ou un, para valer entre embalagens diferentes.
export function comparar(precoHoje, tamanho, ultimo, menor) {
  const hoje = precoHoje / tamanho;
  const diferenca = hoje - ultimo;
  // Diferença menor que um centavo é só arredondamento.
  const igual = centavos(hoje) === centavos(ultimo);
  return {
    hoje,
    situacao: igual ? "igual" : diferenca > 0 ? "caro" : "barato",
    porUnidade: Math.abs(diferenca),
    naEmbalagem: Math.abs(diferenca * tamanho),
    porcentagem: Math.abs(diferenca / ultimo) * 100,
    recorde: centavos(hoje) < centavos(menor),
  };
}

// As compras vêm da mais recente à mais antiga; no empate, fica a mais recente.
export const menorCompra = (compras) =>
  compras.reduce((menor, compra) => (compra.preco < menor.preco ? compra : menor));

// Última compra de cada marca, da mais barata à mais cara por kg, L ou un.
export function porMarca(compras) {
  const ultimas = new Map();
  for (const compra of compras) {
    const marca = compra.marca ?? "";
    if (!ultimas.has(marca)) ultimas.set(marca, compra);
  }
  return [...ultimas]
    .map(([marca, ultima]) => ({ marca, ultima }))
    .sort((a, b) => a.ultima.preco - b.ultima.preco);
}

// Posições no gráfico, da compra mais antiga à mais recente. A distância horizontal
// acompanha o tempo entre as compras.
export function pontos(compras, largura, altura, margem) {
  const antigas = [...compras].reverse();
  const dias = antigas.map((compra) => Date.parse(compra.data) / 86_400_000);
  const precos = antigas.map((compra) => compra.preco);
  const escala = (valores, valor, tamanho) => {
    const minimo = Math.min(...valores);
    const intervalo = Math.max(...valores) - minimo;
    const fracao = intervalo ? (valor - minimo) / intervalo : 0.5;
    return margem + fracao * (tamanho - 2 * margem);
  };
  return antigas.map((compra, i) => ({
    x: escala(dias, dias[i], largura),
    y: altura - escala(precos, precos[i], altura),
    compra,
  }));
}
