import assert from "node:assert/strict";
import test from "node:test";

import { dataCurta, filtrar, medida, normalizar } from "../web/static/busca.js";

const item = (nome, busca = normalizar(nome)) => ({ nome, busca });
const itens = [
  item("Creme de leite"),
  item("LTE INT FICTICIO 1L", "lte int ficticio 1l leite integral"),
  item("Leite integral"),
  item("Café"),
  item("Ovo branco"),
  item("Renovo multiuso"),
];
const nomes = (digitado) => filtrar(itens, digitado).map((i) => i.nome);

test("ignora acentos, maiúsculas e pontuação", () => {
  assert.equal(normalizar("  AÇÚCAR C/Baunilha "), "acucar c baunilha");
  assert.deepEqual(nomes("CAFE"), ["Café"]);
  assert.deepEqual(nomes("café"), ["Café"]);
});

test("encontra a abreviação e mostra os nomes exatos primeiro", () => {
  assert.deepEqual(nomes("leite"), [
    "Creme de leite",
    "Leite integral",
    "LTE INT FICTICIO 1L",
  ]);
});

test("aceita parte do nome, vários termos e plural", () => {
  assert.deepEqual(nomes("integ lei"), ["Leite integral", "LTE INT FICTICIO 1L"]);
  assert.deepEqual(nomes("ovos"), ["Ovo branco", "Renovo multiuso"]);
  assert.deepEqual(nomes("leite café"), []);
});

test("sem nada digitado, mostra tudo", () => {
  assert.equal(filtrar(itens, " , ").length, itens.length);
});

test("formata medidas e datas", () => {
  assert.equal(medida(0.395, "kg"), "395 g");
  assert.equal(medida(0.9, "L"), "900 ml");
  assert.equal(medida(1.5, "L"), "1,5 L");
  assert.equal(medida(12, "un"), "12 un");
  assert.equal(dataCurta("2026-12-01"), "01/12/2026");
});
