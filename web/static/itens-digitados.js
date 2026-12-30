// Contas e leitura dos itens digitados, sem tocar na página.
// Testadas em tests/itens-digitados.test.mjs.
import { lerNumero } from "./preco.js";

const centavos = (valor) => Math.round((valor ?? 0) * 100);

export const comVirgula = (valor) => valor.toFixed(2).replace(".", ",");

// Quantidade x preço, em reais com vírgula. Vazio enquanto faltar um dos dois.
export function totalDoItem(quantidade, preco) {
  const [q, p] = [lerNumero(quantidade), lerNumero(preco)];
  if (!q || !p) return "";
  // A soma minúscula corrige contas como 1,005 x 100 = 100,49999...
  return comVirgula(Math.round(q * p * 100 + 1e-6) / 100);
}

// Em centavos inteiros, para a soma não acumular erro. "falta" é negativo se passou.
// No cupom, "Valor total" é a soma antes do desconto: também bate.
export function fechar(totais, desconto, total) {
  const soma = totais.reduce((parcial, texto) => parcial + centavos(lerNumero(texto)), 0);
  const informado = centavos(lerNumero(total));
  const falta = informado === soma ? 0 : informado + centavos(lerNumero(desconto)) - soma;
  return { soma: soma / 100, falta: falta / 100 };
}

// "BANANA PRATA; 1,250; KG; 4,00; 5,00", um item por linha.
export function lerItens(texto) {
  const itens = [];
  for (const linha of texto.split("\n").filter((l) => l.trim())) {
    const partes = linha.split(/[;\t]/).map((parte) => parte.trim());
    const [descricao, quantidade, unidade, preco, total] = partes;
    const lidos = [quantidade, preco, ...(total ? [total] : [])];
    if (!descricao || !unidade || !lidos.every((numero) => numero && lerNumero(numero))) {
      throw new Error(`Não entendi a linha: ${linha.trim()}`);
    }
    itens.push({
      descricao,
      quantidade,
      unidade: unidade.toUpperCase(),
      preco_unitario: preco,
      valor_total: total || totalDoItem(quantidade, preco),
    });
  }
  return itens;
}
