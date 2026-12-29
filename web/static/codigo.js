// Regras do código de barras, sem tocar na página. Testadas em tests/codigo.test.mjs.
import { normalizar } from "./busca.js";
import { mesmoTamanho } from "./preco.js";

// Confere o código, como ler_codigo() em comparador/codigos.py.
// Devolve { codigo } com 8 ou 13 números, ou { erro } com o motivo.
export function lerCodigo(texto) {
  let codigo = texto.replace(/[\s.-]/g, "");
  if (/^\d{12}$/.test(codigo)) codigo = `0${codigo}`; // UPC, dos Estados Unidos
  const soma = [...codigo]
    .reverse()
    .reduce((total, n, i) => total + Number(n) * (i % 2 ? 3 : 1), 0);
  if (!/^(\d{8}|\d{13})$/.test(codigo) || soma % 10) {
    return { erro: "Código de barras inválido. Confira os números." };
  }
  if (codigo[0] === "2") {
    return {
      daLoja: true,
      erro: "Esta etiqueta é da própria loja e muda a cada pesagem. Use a busca.",
    };
  }
  return { codigo };
}

// Uma linha é uma descrição e unidade da nota, com a compra mais recente dela. É ela, e
// não o produto, que diz a marca e o tamanho exatos da embalagem.
export function listarLinhas(itens) {
  const linhas = [];
  for (const item of itens) {
    const vistas = new Set();
    for (const compra of item.compras) {
      const chave = `${compra.descricao}|${compra.vendido}`;
      // Uma lista guardada por uma versão antiga do site não tem a descrição.
      if (!compra.descricao || vistas.has(chave)) continue;
      vistas.add(chave);
      const nome = [item.nome, compra.marca].filter(Boolean).join(" ");
      linhas.push({ item, compra, nome, busca: item.busca });
    }
  }
  return linhas;
}

const mesmaMarca = (a, b) => normalizar(a ?? "") === normalizar(b ?? "");

// `ligacao` vem de /precos.json: [descrição, unidade] de uma linha da nota ou, para o que
// nunca foi comprado, [id do tipo, marca, tamanho].
export function acharLinha(itens, ligacao) {
  if (!ligacao) return undefined;
  if (ligacao.length === 3) return acharExato(itens, ligacao);
  return listarLinhas(itens).find(
    ({ compra }) => compra.descricao === ligacao[0] && compra.vendido === ligacao[1],
  );
}

// Depois da primeira nota com a mesma marca e tamanho, vale a compra. Antes disso, `nova`
// avisa que não há preço pago.
function acharExato(itens, [id, marca, tamanho]) {
  const item = itens.find((candidato) => candidato.id === id);
  if (!item) return undefined;
  const comprada = item.compras.find(
    (compra) => mesmaMarca(compra.marca, marca) && mesmoTamanho(compra.embalagem, tamanho),
  );
  const compra = comprada ?? { nova: true, marca, embalagem: tamanho };
  return { item, compra, nome: `${item.nome} ${marca}` };
}

// Os códigos de uma compra, ligados à linha da nota ou ao tipo, marca e tamanho dela.
export const codigosDaCompra = (codigos, item, compra) =>
  Object.keys(codigos).filter((codigo) => {
    const ligacao = codigos[codigo];
    if (ligacao.length === 3) {
      const [id, marca, tamanho] = ligacao;
      return (
        id === item.id &&
        mesmaMarca(marca, compra.marca) &&
        mesmoTamanho(tamanho, compra.embalagem)
      );
    }
    return ligacao[0] === compra.descricao && ligacao[1] === compra.vendido;
  });

// Os códigos com esta mesma ligação. A mesma linha da nota pode ter mais de um.
export const codigosDaLigacao = (codigos, ligacao) =>
  Object.keys(codigos).filter((codigo) => String(codigos[codigo]) === String(ligacao));

// "1 l", "500 g" ou "12 x 350 ml" em kg ou L; null se não der para entender.
export function lerTamanho(texto) {
  const achado = texto
    .toLowerCase()
    .match(/(?:(\d+)\s*x\s*)?(\d+(?:[.,]\d+)?)\s*(kg|g|ml|cl|l)\b/);
  if (!achado) return null;
  const [, pacotes, numero, medida] = achado;
  const [unidade, parte] = {
    kg: ["kg", 1],
    g: ["kg", 0.001],
    l: ["L", 1],
    cl: ["L", 0.01],
    ml: ["L", 0.001],
  }[medida];
  const quantidade = Number(pacotes ?? 1) * Number(numero.replace(",", ".")) * parte;
  return { quantidade, unidade };
}

const palavras = (texto) =>
  normalizar(texto)
    .split(" ")
    .filter((palavra) => palavra.length > 2 && !/^\d/.test(palavra));

// As linhas mais parecidas com o produto consultado, da melhor para a pior. Só sugere:
// quem confirma é a pessoa.
export function sugerir(linhas, { nome, marca, tamanho }, limite = 3) {
  const donome = new Set(palavras(nome));
  const damarca = new Set(palavras(marca));
  for (const palavra of damarca) donome.delete(palavra);
  const medida = lerTamanho(tamanho) ?? lerTamanho(nome);

  const pontuar = ({ item, compra, nome: daLinha, busca }) => {
    const escritas = palavras(`${daLinha} ${compra.descricao}`);
    // As notas cortam as palavras: "ITAMB" vale por "itambe".
    const escrita = (palavra) =>
      escritas.some((e) => e === palavra || (e.length > 3 && palavra.startsWith(e)));
    let iguais = 0;
    for (const palavra of donome) {
      // `busca` traz as abreviações por extenso, mas junta todas as marcas do produto.
      if (escrita(palavra) || busca.split(" ").includes(palavra)) iguais += 1;
    }
    // Só a marca não basta: ela faz leite, manteiga e requeijão.
    if (donome.size && !iguais) return 0;
    let pontos = iguais / Math.max(donome.size, 1);
    if ([...damarca].some(escrita)) pontos += 1;
    else if (!iguais) return 0;
    if (
      medida?.unidade === item.unidade &&
      Math.abs(medida.quantidade - compra.embalagem) < 0.001
    ) {
      pontos += 0.5;
    }
    return pontos;
  };
  return linhas
    .map((linha) => [pontuar(linha), linha])
    .filter(([pontos]) => pontos >= 0.5)
    .sort(([a], [b]) => b - a)
    .slice(0, limite)
    .map(([, linha]) => linha);
}
