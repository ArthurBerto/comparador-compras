// Contas do carrinho, sem tocar na página. Testadas em tests/carrinho.test.mjs.
import { medida } from "./busca.js";
import { escolherMedidas, outrosExatos } from "./preco.js";

// A soma minúscula corrige contas como 1,005 x 100 = 100,49999...
const centavos = (valor) => Math.round(valor * 100 + 1e-6);

export const totalDaLinha = ({ quantidade, preco }) => centavos(quantidade * preco) / 100;

// Em centavos inteiros, para a soma não acumular erro.
export const somar = (linhas) =>
  linhas.reduce((soma, linha) => soma + centavos(totalDaLinha(linha)), 0) / 100;

// Um item por peso conta como um, seja qual for o peso.
export function contar(linhas) {
  const total = linhas.reduce(
    (soma, { porPeso, quantidade }) => soma + (porPeso ? 1 : quantidade),
    0,
  );
  return `${total} ${total === 1 ? "item" : "itens"}`;
}

// Uma linha nova a partir de uma compra. O último preço pago é só a sugestão.
export function criarLinha({ item, compra, nome = item.nome }) {
  const porPeso = compra.vendido?.toUpperCase() === "KG";
  const preco = compra.nova ? null : centavos(compra.pago) / 100;
  const compras = item.compras ?? [];
  return {
    nome,
    detalhe: [compra.descricao, !porPeso && medida(compra.embalagem, item.unidade)]
      .filter(Boolean)
      .join(" · "),
    categoria: item.categoria ?? null,
    // Como em /precos.json: diz se é a mesma embalagem que já está no carrinho.
    ligacao: compra.nova
      ? [item.id, compra.marca, compra.embalagem]
      : compra.descricao
        ? [compra.descricao, compra.vendido]
        : null,
    porPeso,
    quantidade: porPeso ? null : 1,
    preco,
    anterior: compra.nova ? null : { preco, data: compra.data, porPeso },
    // Vai junto para comparar com as outras marcas e tamanhos mesmo sem internet.
    unidade: item.unidade,
    tamanho: porPeso ? null : compra.embalagem,
    base: compras.length ? escolherMedidas(compras, item.unidade).base : 1,
    outras: outrosExatos(compras, compra),
  };
}

// A linha do mesmo produto, para somar mais um em vez de repetir. Cada saquinho pesado é
// uma linha própria.
export function acharNoCarrinho(linhas, { codigo, ligacao }) {
  return linhas.find((linha) => {
    if (linha.porPeso) return false;
    if (ligacao) return String(linha.ligacao) === String(ligacao);
    return Boolean(codigo) && !linha.ligacao && linha.codigo === codigo;
  });
}

// Troca a linha com o mesmo id ou põe a nova no começo, à vista.
export const guardarLinha = (linhas, nova) =>
  linhas.some(({ id }) => id === nova.id)
    ? linhas.map((linha) => (linha.id === nova.id ? nova : linha))
    : [nova, ...linhas];

// Quanto mudou, em reais por unidade ou por kg, ou null se não há com o que comparar.
export function mudanca({ preco, porPeso, anterior }) {
  if (!preco || !anterior || anterior.porPeso !== porPeso) return null;
  return (centavos(preco) - centavos(anterior.preco)) / 100;
}

// Quantos kg, L ou un o preço da linha paga, ou null se não dá para saber.
export const tamanhoDoPreco = ({ porPeso, unidade, tamanho }) =>
  porPeso ? (unidade === "kg" ? 1 : null) : (tamanho ?? null);

// Lê o texto guardado no aparelho. O que não der para entender vira carrinho vazio.
export function lerCarrinho(texto) {
  try {
    const { inicio, linhas } = JSON.parse(texto);
    const certas = linhas.filter(
      ({ id, nome, quantidade, preco }) => id && nome && quantidade > 0 && preco > 0,
    );
    return { inicio: certas.length ? inicio : null, linhas: certas };
  } catch {
    return { inicio: null, linhas: [] };
  }
}
