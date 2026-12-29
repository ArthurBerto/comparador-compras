import assert from "node:assert/strict";
import test from "node:test";

import {
  acharLinha,
  codigosDaCompra,
  codigosDaLigacao,
  lerCodigo,
  lerTamanho,
  listarLinhas,
  sugerir,
} from "../web/static/codigo.js";

const compra = (descricao, embalagem, marca = null, data = "2026-01-01") => ({
  descricao,
  vendido: "UN",
  embalagem,
  marca,
  data,
});
const itens = [
  {
    nome: "Leite integral",
    unidade: "L",
    busca: "leite integral frios e laticinios serrana vale lte int serrana 1l",
    compras: [
      compra("LTE INT SERRANA 1L", 1, "Serrana", "2026-02-01"),
      compra("LTE INT VALE 1L", 1, "Vale Fictício"),
      compra("LTE INT SERRANA 1L", 1, "Serrana"),
    ],
  },
  {
    nome: "Manteiga",
    unidade: "kg",
    busca: "manteiga serrana mant 200g",
    compras: [compra("MANT SERRANA 200G", 0.2, "Serrana")],
  },
  {
    nome: "Arroz",
    unidade: "kg",
    busca: "arroz 5kg 1kg",
    compras: [compra("ARROZ 5KG", 5), compra("ARROZ 1KG", 1)],
  },
];
const linhas = listarLinhas(itens);
const nomes = (produto) =>
  sugerir(linhas, { nome: "", marca: "", tamanho: "", ...produto }).map(
    (linha) => linha.compra.descricao,
  );

test("confere os números do código, como o servidor", () => {
  assert.deepEqual(lerCodigo(" 789 0000 000017 "), { codigo: "7890000000017" });
  assert.deepEqual(lerCodigo("40170725"), { codigo: "40170725" });
  assert.deepEqual(lerCodigo("036000291452"), { codigo: "0036000291452" });
  for (const ruim of ["", "7890000000018", "789000000001", "abc"]) {
    assert.match(lerCodigo(ruim).erro, /inválido/);
  }
  assert.match(lerCodigo("2000000000008").erro, /própria loja/);
});

test("cada descrição vira uma linha, com a compra mais recente", () => {
  assert.equal(linhas.length, 5);
  assert.equal(linhas[0].compra.data, "2026-02-01");
  assert.equal(linhas[0].nome, "Leite integral Serrana");
});

test("acha a linha ligada ao código", () => {
  assert.equal(acharLinha(itens, ["ARROZ 1KG", "UN"]).compra.embalagem, 1);
  assert.equal(acharLinha(itens, ["ARROZ 1KG", "KG"]), undefined);
  assert.equal(acharLinha(itens, undefined), undefined);
});

test("ignora listas antigas, sem a descrição da nota", () => {
  assert.deepEqual(listarLinhas([{ nome: "Arroz", compras: [{ pago: 1 }] }]), []);
});

test("entende o tamanho escrito", () => {
  assert.deepEqual(lerTamanho("900 ml"), { quantidade: 0.9, unidade: "L" });
  assert.deepEqual(lerTamanho("1,5L"), { quantidade: 1.5, unidade: "L" });
  assert.deepEqual(lerTamanho("2 x 500 g"), { quantidade: 1, unidade: "kg" });
  assert.equal(lerTamanho("12 unidades"), null);
});

test("sugere pela marca, mesmo com a descrição abreviada", () => {
  const leite = { nome: "Leite UHT Integral", tamanho: "1 L" };
  assert.equal(nomes({ ...leite, marca: "Serrana" })[0], "LTE INT SERRANA 1L");
  assert.equal(nomes({ ...leite, marca: "Vale Fictício" })[0], "LTE INT VALE 1L");
});

test("sugere pelo tamanho quando não há marca", () => {
  assert.equal(nomes({ nome: "Arroz branco", tamanho: "1 kg" })[0], "ARROZ 1KG");
  assert.equal(nomes({ nome: "Arroz branco", tamanho: "5 kg" })[0], "ARROZ 5KG");
});

test("não sugere só porque a marca ou o tamanho são iguais", () => {
  assert.deepEqual(nomes({ nome: "Requeijão cremoso", marca: "Serrana" }), []);
  assert.deepEqual(nomes({ nome: "Feijão", tamanho: "1 kg" }), []);
});

test("acha todos os códigos da mesma linha, e só dela", () => {
  const codigos = {
    7890000000017: ["LTE INT VALE 1L", "UN"],
    7890000000024: ["LTE INT SERRANA 1L", "UN"],
    7890000000031: ["LTE INT VALE 1L", "UN"],
    7890000000048: ["LTE INT VALE 1L", "CX"],
  };
  assert.deepEqual(codigosDaLigacao(codigos, ["LTE INT VALE 1L", "UN"]), [
    "7890000000017",
    "7890000000031",
  ]);
  assert.deepEqual(codigosDaLigacao(codigos, ["OUTRA", "UN"]), []);
});

test("um código nunca comprado aponta para tipo, marca e tamanho", () => {
  const arroz = { id: "12", nome: "Arroz", unidade: "kg", compras: [] };
  const ligacao = ["12", "Prato Fictício", 2];
  const nova = acharLinha([arroz], ligacao);
  assert.equal(nova.nome, "Arroz Prato Fictício");
  assert.deepEqual(nova.compra, { nova: true, marca: "Prato Fictício", embalagem: 2 });
  assert.equal(acharLinha([], ligacao), undefined); // o tipo deixou de existir

  // Depois da nota, vale a compra da mesma marca e do mesmo tamanho.
  const outra = compra("ARROZ PRATO FICT 5KG", 5, "Prato Fictício");
  const paga = compra("ARROZ PRATO FICT 2KG", 2, "PRATO FICTICIO");
  const comprado = { ...arroz, compras: [outra, paga] };
  assert.equal(acharLinha([comprado], ligacao).compra, paga);
  assert.deepEqual(codigosDaCompra({ 7890000000017: ligacao }, comprado, paga), [
    "7890000000017",
  ]);
  assert.deepEqual(codigosDaCompra({ 7890000000017: ligacao }, comprado, outra), []);
});
