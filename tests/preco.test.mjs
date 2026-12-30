import assert from "node:assert/strict";
import test from "node:test";

import {
  comparar,
  compararComExato,
  escolherMedidas,
  lerNumero,
  levado,
  menorCompra,
  outrosExatos,
  pontos,
  porExato,
  precoPor,
} from "../web/static/preco.js";

test("lê números como são digitados no Brasil", () => {
  assert.equal(lerNumero("5,99"), 5.99);
  assert.equal(lerNumero(" R$ 5.99 "), 5.99);
  assert.equal(lerNumero("1.234,56"), 1234.56);
  assert.equal(lerNumero(",5"), 0.5);
  assert.equal(lerNumero("5,"), 5);
  for (const invalido of ["", "0", "0,00", "-5", "abc", "5,9,9", "1e3", ","]) {
    assert.equal(lerNumero(invalido), null, invalido);
  }
});

test("mais caro que a última compra", () => {
  const conta = comparar(5.99, 1, 5.49, 5.29);
  assert.equal(conta.situacao, "caro");
  assert.equal(conta.porUnidade.toFixed(2), "0.50");
  assert.equal(conta.porcentagem.toFixed(1), "9.1");
  assert.equal(conta.recorde, false);
});

test("compara embalagens de tamanhos diferentes", () => {
  // Antes: 5 kg por R$ 25 (R$ 5/kg). Hoje: 2 kg por R$ 9 (R$ 4,50/kg).
  const conta = comparar(9, 2, 5, 4.8);
  assert.equal(conta.situacao, "barato");
  assert.equal(conta.hoje, 4.5);
  assert.equal(conta.porUnidade, 0.5);
  assert.equal(conta.naEmbalagem, 1);
  assert.equal(conta.porcentagem.toFixed(1), "10.0");
  assert.equal(conta.recorde, true);
});

test("ignora diferença de arredondamento", () => {
  // 395 g por R$ 6,49 dá R$ 16,430379.../kg; o servidor envia 4 casas.
  const conta = comparar(6.49, 0.395, 16.4304, 16.4304);
  assert.equal(conta.situacao, "igual");
  assert.equal(conta.recorde, false);
});

const compras = [
  { data: "2026-12-31", preco: 5 },
  { data: "2026-12-11", preco: 7 },
  { data: "2026-12-01", preco: 5 },
];

test("no empate, o menor preço é o da compra mais recente", () => {
  assert.equal(menorCompra(compras), compras[0]);
});

test("o gráfico respeita o tempo e põe o preço maior em cima", () => {
  const lugares = pontos(compras, 320, 130, 10);
  assert.deepEqual(lugares.map(({ x }) => x), [10, 110, 310]);
  assert.deepEqual(lugares.map(({ y }) => y), [120, 10, 120]);
});

test("o gráfico aceita compras com o mesmo preço ou no mesmo dia", () => {
  const iguais = [compras[0], compras[0]];
  assert.deepEqual(pontos(iguais, 320, 130, 10).map(({ x, y }) => [x, y]), [
    [160, 65],
    [160, 65],
  ]);
});

test("uma diferença que não aparece na tela não vira subida nem menor preço", () => {
  // R$ 2,99/kg nas duas; a divisão do total arredondado pelo peso deixa a sobra.
  const quase = [
    { data: "2026-12-29", preco: 2.991 },
    { data: "2026-12-19", preco: 2.988 },
  ];
  assert.deepEqual(pontos(quase, 320, 130, 10).map(({ y }) => y), [65, 65]);
  assert.equal(menorCompra(quase), quase[0]);
  // Em um pacote de 5 kg, a mesma diferença passa de um centavo e aparece.
  assert.equal(menorCompra(quase, 5), quase[1]);
  assert.deepEqual(pontos(quase, 320, 130, 10, 5).map(({ y }) => y), [120, 10]);
});

test("escreve quanto se levou em cada compra", () => {
  const banana = { embalagem: 1, vendido: "KG" };
  assert.equal(levado({ ...banana, quantidade: 0.857 }, "kg"), "857 g");
  assert.equal(levado({ ...banana, quantidade: 1.235 }, "kg"), "1,235 kg");
  assert.equal(levado({ embalagem: 1, vendido: "UN", quantidade: 3 }, "un"), "3 un");
  assert.equal(levado({ embalagem: 5, vendido: "UN", quantidade: 1 }, "kg"), "5 kg");
  assert.equal(levado({ embalagem: 5, vendido: "UN", quantidade: 2 }, "kg"), "2 × 5 kg");
  assert.equal(levado({ embalagem: 1, vendido: "UN", quantidade: 12 }, "L"), "12 × 1 L");
  assert.equal(levado({ embalagem: 5, vendido: "UN" }, "kg"), "5 kg"); // lista antiga
});

test("junta por marca e tamanho, do mais barato ao mais caro", () => {
  const compras = [
    { marca: "B", embalagem: 2, preco: 6 },
    { marca: null, embalagem: 2, preco: 7 },
    { marca: "A", embalagem: 2, preco: 5 },
    { marca: "B", embalagem: 2, preco: 4 },
    { marca: "B", embalagem: 5, preco: 3 },
    { embalagem: 2, preco: 1 }, // cópia guardada antes de existir marca
  ];
  assert.deepEqual(
    porExato(compras).map((e) => [e.marca, e.ultima.embalagem, e.ultima.preco, e.compras.length]),
    [["B", 5, 3, 1], ["A", 2, 5, 1], ["B", 2, 6, 2], ["", 2, 7, 2]],
  );
});

test("escolhe a quantidade em que o preço faz sentido", () => {
  const medidas = (unidade, ...tamanhos) =>
    escolherMedidas(tamanhos.map((embalagem) => ({ embalagem })), unidade);
  assert.deepEqual(medidas("kg", 0.0415, 0.0415), { base: 0.1, principal: 0.0415 });
  assert.deepEqual(medidas("kg", 0.2, 0.4), { base: 0.1, principal: 0.1 });
  assert.deepEqual(medidas("L", 0.6, 2), { base: 1, principal: 1 });
  assert.deepEqual(medidas("kg", 5), { base: 1, principal: 5 });
  assert.deepEqual(medidas("un", 12, 30), { base: 1, principal: 1 });
});

test("escreve o preço com a quantidade", () => {
  const texto = (...dados) => precoPor(...dados).replace(/\s/g, " ").replace("\u200b", "");
  assert.equal(texto(30, 1, "kg"), "R$ 30,00/kg");
  assert.equal(texto(59, 0.1, "kg"), "R$ 5,90/100 g");
  assert.equal(texto(8.8, 0.6, "L"), "R$ 5,28 por 600 ml");
});

test("compara o preço da prateleira com outras marcas e tamanhos", () => {
  const pagas = [
    { marca: "Serra", preco: 8, embalagem: 2, data: "2026-12-28" },
    { marca: "Vale", preco: 7, embalagem: 5, data: "2026-11-28" },
  ];
  const marcas = (naMao) => outrosExatos(pagas, naMao).map(({ marca }) => marca);
  assert.deepEqual(marcas({ marca: "SERRA", embalagem: 2 }), ["Vale"]);
  // Outro tamanho também se compara com a própria marca.
  assert.deepEqual(marcas({ marca: "Serra", embalagem: 1 }), ["Vale", "Serra"]);

  const [vale] = outrosExatos(pagas, { marca: "Serra", embalagem: 2 });
  const escrever = (...hoje) =>
    compararComExato(vale, "kg", 1, ...hoje).replaceAll("\u00a0", " ");
  assert.equal(escrever(null, 2), "Vale 5 kg: R$ 7,00/kg em 28/11/2026");
  assert.match(escrever(16, 2), /^▲ 14,3% mais caro que Vale 5 kg: R\$ 7,00\/kg/);
  assert.match(escrever(12.6, 2), /^▼ 10% mais barato que Vale 5 kg/);
  assert.match(escrever(14, 2), /^= Mesmo preço que Vale 5 kg/);
});
