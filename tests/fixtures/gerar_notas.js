// Gera as notas FICTÍCIAS usadas nos testes, imitando a página do portal da SEF-MG.
// Os arquivos ficam no Git; só rode de novo se o layout mudar:
//   node tests/fixtures/gerar_notas.js   (exige Playwright com Chromium)
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const CNPJ = "00000000000000";

function chave(numero) {
  const base = "312601" + CNPJ + "65001" + String(numero).padStart(9, "0") + "100000000";
  let soma = 0;
  [...base].reverse().forEach((c, i) => (soma += Number(c) * (2 + (i % 8))));
  const digito = 11 - (soma % 11);
  const k = base + (digito > 9 ? 0 : digito);
  const p = (a, b) => k.slice(a, b);
  return `${p(0, 2)}-${p(2, 4)}/${p(4, 6)}-${p(6, 8)}.${p(8, 11)}.${p(11, 14)}/${p(14, 18)}-${p(18, 20)}-${p(20, 22)}-${p(22, 25)}-${p(25, 28)}.${p(28, 31)}.${p(31, 34)}-${p(34, 37)}.${p(37, 40)}.${p(40, 44)}`;
}

const reais = (v) => "R$ " + v.toLocaleString("pt-BR", { minimumFractionDigits: 2 });
const tabela = (cabecalho, linhas) =>
  `<table><thead><tr>${cabecalho.map((c) => `<th>${c}</th>`).join("")}</tr></thead>
   <tbody>${linhas.map((l) => `<tr>${l.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;

const pagina = ({ numero, itens, total, situacao = "AUTORIZADA" }) => `
<style>
  body { font: 12px sans-serif } h3 { font-weight: normal }
  table { width: 100%; border-collapse: collapse }
  /* O leitor localiza as células pelo fundo branco, como no portal. */
  th, td { text-align: left; border-bottom: 1px solid #ddd; padding: 4px 2px; background: #fff }
  .painel { border: 1px solid #ddd; padding: 12px }
</style>
<h2>Consulta Completa - Ambiente de Produção</h2>
${tabela(["Chave de acesso"], [[chave(numero) + "<!-- fictícia, gitleaks:allow -->"]])}
<div class="painel">
  <h3>NFC-e</h3>
  ${tabela(["Modelo", "Série", "Número", "Data Emissão"], [["65", "1", numero, "15/01/2026 10:00:00"]])}
  <h3>Valores</h3>
  ${tabela(["Valor total do serviço", "Base de Cálculo ICMS", "Valor ICMS"], [[reais(total), "R$ 0,00", "R$ 0,00"]])}
  <h3>Emitente</h3>
  ${tabela(["CNPJ", "Nome / Razão Social", "Inscrição Estadual", "UF"], [[CNPJ, "MERCADO FICTICIO LTDA", "0000000000000", "MG"]])}
  <h3>Destinatário</h3>
  ${tabela(["Nome / Razão Social", "UF"], [["PESSOA FICTICIA", "MG"]])}
  <h3>Produtos e Serviços</h3>
  ${tabela(
    ["Número", "Descrição", "Quantidade", "Unidade Comercial", "Valor Unitário", "Valor(R$)"],
    itens.map(([d, q, u, p, t], i) => [i + 1, d, q.toFixed(4), u, reais(p), reais(t)]),
  )}
  <p><b>Situação atual: ${situacao}</b></p>
</div>`;

const curta = [
  ["BANANA FICTICIA", 0.79, "KG", 4.99, 3.94],
  ["ARROZ FICTICIO 5KG", 2, "UN", 25.5, 51],
];
const longa = Array.from({ length: 60 }, (_, i) => [`PRODUTO FICTICIO ${i + 1}`, 1, "UN", 2.5, 2.5]);
longa[9][0] = "PRODUTO FICTICIO COM DESCRICAO MUITO COMPRIDA QUE OCUPA MAIS DE UMA LINHA NA TABELA IMPRESSA";
longa[19] = ["CARNE FICTICIA", 10, "KG", 123.45, 1234.5];

const notas = {
  "nota.pdf": { numero: 1, itens: curta, total: 54.94 },
  // Várias páginas, descrição em duas linhas, milhar e R$ 10,00 de desconto.
  "nota_longa.pdf": { numero: 2, itens: longa, total: 1372 },
  "nota_cancelada.pdf": { numero: 3, itens: curta, total: 54.94, situacao: "CANCELADA" },
};

(async () => {
  const navegador = await chromium.launch();
  const aba = await navegador.newPage();
  for (const [nome, nota] of Object.entries(notas)) {
    await aba.setContent(pagina(nota));
    await aba.pdf({ path: path.join(__dirname, nome), format: "A4", margin: { top: "1cm", bottom: "1cm", left: "1cm", right: "1cm" } });
  }
  const html = `<!DOCTYPE html>\n<meta charset="utf-8">${pagina(notas["nota.pdf"])}\n`;
  fs.writeFileSync(path.join(__dirname, "nota.html"), html);
  await navegador.close();
})();
