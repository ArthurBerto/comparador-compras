import assert from "node:assert/strict";
import test from "node:test";

import {
  acharNoCarrinho,
  contar,
  criarLinha,
  guardarLinha,
  lerCarrinho,
  mudanca,
  somar,
  tamanhoDoPreco,
  totalDaLinha,
} from "../web/static/carrinho.js";

const arroz = { nome: "Arroz", categoria: "Mercearia", unidade: "kg" };
const compra = {
  descricao: "ARROZ 5KG",
  vendido: "UN",
  embalagem: 5,
  pago: 25,
  data: "2026-01-01",
};
const linha = (quantidade, preco, resto = {}) => ({
  id: "1",
  nome: "x",
  porPeso: false,
  quantidade,
  preco,
  ...resto,
});

test("arredonda cada linha aos centavos, como no caixa", () => {
  assert.equal(totalDaLinha(linha(0.335, 9.99)), 3.35);
  assert.equal(totalDaLinha(linha(1.005, 100)), 100.5);
  assert.equal(somar([linha(1, 0.1), linha(1, 0.2)]), 0.3);
  assert.equal(somar([]), 0);
});

test("conta as unidades, e cada item pesado como um", () => {
  assert.equal(contar([]), "0 itens");
  assert.equal(contar([linha(1, 5)]), "1 item");
  assert.equal(contar([linha(3, 5), linha(1.25, 5, { porPeso: true })]), "4 itens");
});

test("sugere o último preço pago", () => {
  const nova = criarLinha({ item: arroz, compra, nome: "Arroz Vale" });
  assert.equal(nova.nome, "Arroz Vale");
  assert.equal(nova.detalhe, "ARROZ 5KG · 5 kg");
  assert.equal(nova.quantidade, 1);
  assert.equal(nova.preco, 25);
  assert.equal(mudanca(nova), 0);
});

test("item vendido por kg pede o peso", () => {
  const banana = { ...compra, descricao: "BANANA", vendido: "kg", embalagem: 1, pago: 4.996 };
  const nova = criarLinha({ item: { nome: "Banana", unidade: "kg" }, compra: banana });
  assert.equal(nova.porPeso, true);
  assert.equal(nova.quantidade, null);
  assert.equal(nova.preco, 5);
  assert.equal(nova.detalhe, "BANANA");
});

test("aceita compras de uma lista antiga, sem a descrição", () => {
  const nova = criarLinha({ item: arroz, compra: { pago: 5, embalagem: 1 } });
  assert.equal(nova.ligacao, null);
  assert.equal(nova.porPeso, false);
});

test("mostra quanto mudou, só com a mesma forma de venda", () => {
  const anterior = { preco: 5.49, porPeso: false };
  assert.equal(mudanca(linha(2, 5.99, { anterior })), 0.5);
  assert.equal(mudanca(linha(2, 4.99, { anterior })), -0.5);
  assert.equal(mudanca(linha(2, 4.99, { anterior, porPeso: true })), null);
  assert.equal(mudanca(linha(2, 4.99)), null);
});

test("acha o mesmo produto no carrinho", () => {
  const ligada = linha(1, 5, { id: "a", codigo: "1", ligacao: ["ARROZ 5KG", "UN"] });
  const nova = linha(1, 5, { id: "b", codigo: "2", ligacao: null });
  const pesada = linha(1, 5, { id: "c", ligacao: ["BANANA", "KG"], porPeso: true });
  const linhas = [ligada, nova, pesada];
  assert.equal(acharNoCarrinho(linhas, { ligacao: ["ARROZ 5KG", "UN"] }), ligada);
  assert.equal(acharNoCarrinho(linhas, { codigo: "2" }), nova);
  // O código 1 estava ligado ao arroz: trocado o produto, a linha é outra.
  assert.equal(acharNoCarrinho(linhas, { codigo: "1", ligacao: ["X", "UN"] }), undefined);
  assert.equal(acharNoCarrinho(linhas, { ligacao: ["BANANA", "KG"] }), undefined);
  assert.equal(acharNoCarrinho(linhas, {}), undefined);
});

test("troca a linha existente ou põe a nova no começo", () => {
  const [a, b] = [linha(1, 5, { id: "a" }), linha(1, 6, { id: "b" })];
  assert.deepEqual(guardarLinha([a], b), [b, a]);
  assert.deepEqual(guardarLinha([b, a], { ...a, quantidade: 2 }), [
    b,
    { ...a, quantidade: 2 },
  ]);
});

test("um carrinho guardado com defeito não trava a página", () => {
  const vazio = { inicio: null, linhas: [] };
  for (const ruim of [null, "", "{}", "[1", '{"linhas":[{"id":"1"}]}']) {
    assert.deepEqual(lerCarrinho(ruim), vazio);
  }
  const certo = { inicio: 5, linhas: [linha(1, 5)] };
  assert.deepEqual(lerCarrinho(JSON.stringify(certo)), certo);
});

test("o que nunca foi comprado entra sem preço, com as outras marcas para comparar", () => {
  const item = { ...arroz, id: "12", compras: [{ ...compra, preco: 5, marca: "Vale" }] };
  const nova = { nova: true, marca: "Serra", embalagem: 2 };
  const linhaNova = criarLinha({ item, compra: nova, nome: "Arroz Serra" });
  assert.equal(linhaNova.preco, null);
  assert.equal(linhaNova.anterior, null);
  assert.equal(linhaNova.detalhe, "2 kg");
  assert.deepEqual(linhaNova.ligacao, ["12", "Serra", 2]);
  assert.deepEqual(linhaNova.outras, [
    { marca: "Vale", preco: 5, embalagem: 5, data: "2026-01-01" },
  ]);
  assert.equal(tamanhoDoPreco(linhaNova), 2);
  assert.equal(tamanhoDoPreco({ ...linhaNova, porPeso: true }), 1);
  assert.equal(tamanhoDoPreco(linha(1, 5)), null); // carrinho de uma versão antiga
});
