import assert from "node:assert/strict";
import test from "node:test";

import { fechar, lerItens, totalDoItem } from "../web/static/itens-digitados.js";

test("calcula o total do item em centavos", () => {
  assert.equal(totalDoItem("1,250", "4,00"), "5,00");
  assert.equal(totalDoItem("1,005", "100"), "100,50");
  assert.equal(totalDoItem("", "4,00"), "");
});

test("compara a soma com o total pago", () => {
  assert.deepEqual(fechar(["0,10", "0,20"], "", "0,30"), { soma: 0.3, falta: 0 });
  assert.equal(fechar(["10,00"], "1,00", "9,00").falta, 0);
  assert.equal(fechar(["10,00"], "1,00", "10,00").falta, 0); // total antes do desconto
  assert.equal(fechar(["10,00"], "", "12,50").falta, 2.5);
  assert.equal(fechar(["10,00"], "", "9,99").falta, -0.01);
});

test("lê itens colados, com ou sem o total", () => {
  assert.deepEqual(lerItens("PERA; 0,504; kg; 10,00; 5,04\n\nALFACE;2;UN;3,50"), [
    {
      descricao: "PERA",
      quantidade: "0,504",
      unidade: "KG",
      preco_unitario: "10,00",
      valor_total: "5,04",
    },
    {
      descricao: "ALFACE",
      quantidade: "2",
      unidade: "UN",
      preco_unitario: "3,50",
      valor_total: "7,00",
    },
  ]);
});

test("recusa uma linha incompleta e diz qual", () => {
  for (const linha of ["PERA; 1; KG", "PERA; x; KG; 3", "; 1; KG; 3", "PERA 1 KG 3"]) {
    assert.throws(() => lerItens(`UVA;1;KG;3\n${linha}`), /Não entendi a linha: /, linha);
  }
});
