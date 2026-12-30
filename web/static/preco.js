// Contas da tela do item, sem tocar na página. Testadas em tests/preco.test.mjs.
import { MENORES, dataCurta, medida, normalizar, reais } from "./busca.js";

export const mesmoTamanho = (a, b) => Math.abs(a - b) < 1e-9;

// Em que quantidade mostrar os preços de um item. Por kg, um chocolate de 41,5 g
// parece custar uma fortuna. A mesma regra existe em comparador/comparacao.py.
export function escolherMedidas(compras, unidade) {
  const tamanhos = compras.map((compra) => compra.embalagem);
  const [menor, maior] = [Math.min(...tamanhos), Math.max(...tamanhos)];
  // Se só há embalagens pequenas, compara por 100 g ou 100 ml.
  const base = maior < 1 && MENORES[unidade] ? 0.1 : 1;
  // Com um tamanho só, o preço da embalagem já é comparável entre as compras.
  return { base, principal: mesmoTamanho(menor, maior) ? maior : base };
}

// "R$ 30,00/kg", "R$ 5,90/100 g" ou "R$ 12,98 por 220 g".
export function precoPor(preco, quantidade, unidade) {
  const valor = reais(preco * quantidade);
  if (quantidade === 1) return `${valor}/${unidade}`;
  // Em tela estreita, a linha quebra antes de "/100 g", nunca entre o número e o "g".
  const tamanho = medida(quantidade, unidade).replace(" ", "\u00a0");
  return `${valor}${quantidade === 0.1 ? "\u200b/" : " por "}${tamanho}`;
}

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

// As compras vêm da mais recente à mais antiga; no empate, fica a mais recente. Empata o que
// aparece com o mesmo valor na tela, onde os preços são os de `quantidade` kg, L ou un.
export const menorCompra = (compras, quantidade = 1) =>
  compras.reduce((menor, compra) =>
    centavos(compra.preco * quantidade) < centavos(menor.preco * quantidade) ? compra : menor,
  );

// Quanto se levou em uma compra: "857 g", "3 un", "5 kg" ou "2 × 5 kg". Listas guardadas no
// aparelho antes de existir a quantidade mostram só a embalagem.
export function levado({ quantidade = 1, embalagem, vendido }, unidade) {
  const solto = unidade === "un" || vendido?.toUpperCase() === unidade.toUpperCase();
  if (solto && mesmoTamanho(embalagem, 1)) return medida(quantidade, unidade);
  const tamanho = medida(embalagem, unidade);
  if (quantidade === 1) return tamanho;
  return `${quantidade.toLocaleString("pt-BR", { maximumFractionDigits: 3 })} × ${tamanho}`;
}

// As compras de cada produto exato, que é a marca com o tamanho, do mais barato ao mais caro
// por kg, L ou un na última compra.
export function porExato(compras) {
  const exatos = new Map();
  for (const compra of compras) {
    const marca = compra.marca ?? "";
    const chave = `${normalizar(marca)}|${compra.embalagem}`;
    if (!exatos.has(chave)) exatos.set(chave, { marca, ultima: compra, compras: [] });
    exatos.get(chave).compras.push(compra);
  }
  return [...exatos.values()].sort((a, b) => a.ultima.preco - b.ultima.preco);
}

// A última compra de cada marca e tamanho, menos o que está na mão: ele se compara à parte.
export function outrosExatos(compras, { marca, embalagem } = {}) {
  const propria = normalizar(marca ?? "");
  return porExato(compras)
    .map(({ marca: nome, ultima }) => ({
      marca: nome,
      preco: ultima.preco,
      embalagem: ultima.embalagem,
      data: ultima.data,
    }))
    .filter(
      (outro) =>
        normalizar(outro.marca) !== propria || !mesmoTamanho(outro.embalagem, embalagem),
    );
}

// "▼ 12,5% mais barato que Vale 2 kg: R$ 8,00/kg em 28/12/2026". Sem o preço de hoje, só o
// que foi pago.
export function compararComExato(outra, unidade, base, precoHoje, tamanho) {
  const nome = `${outra.marca || "Sem marca"} ${medida(outra.embalagem, unidade)}`;
  const pago = `${precoPor(outra.preco, base, unidade)} em ${dataCurta(outra.data)}`;
  if (!precoHoje || !tamanho) return `${nome}: ${pago}`;
  const { situacao, porcentagem } = comparar(precoHoje, tamanho, outra.preco, outra.preco);
  if (situacao === "igual") return `= Mesmo preço que ${nome}: ${pago}`;
  const quanto = porcentagem.toLocaleString("pt-BR", { maximumFractionDigits: 1 });
  return situacao === "caro"
    ? `▲ ${quanto}% mais caro que ${nome}: ${pago}`
    : `▼ ${quanto}% mais barato que ${nome}: ${pago}`;
}

// Posições no gráfico, da compra mais antiga à mais recente. A distância horizontal
// acompanha o tempo entre as compras. Os preços são os da tela, em centavos: uma diferença que
// não aparece nos números não pode virar uma subida.
export function pontos(compras, largura, altura, margem, quantidade = 1) {
  const antigas = [...compras].reverse();
  const dias = antigas.map((compra) => Date.parse(compra.data) / 86_400_000);
  const precos = antigas.map((compra) => centavos(compra.preco * quantidade));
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
