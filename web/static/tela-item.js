import { MENORES, dataCurta, medida, reais, separarMedida } from "./busca.js";
import { comparar, lerNumero, menorCompra, pontos } from "./preco.js";

const $ = (id) => document.getElementById(id);
let item = null;

const porUnidade = (preco) => `${reais(preco)}/${item.unidade}`;
const onde = (compra) => `${dataCurta(compra.data)} · ${compra.loja}`;

export function mostrarItem(novo) {
  item = novo;
  const [ultima] = item.compras;
  const menor = menorCompra(item.compras);

  $("item-nome").textContent = item.nome;
  $("item-descricoes").textContent = item.padronizado
    ? item.descricoes.join(", ")
    : "Ainda não padronizado: confira o tamanho, estimado pela descrição.";
  $("padronizar").hidden = item.padronizado;
  $("padronizar").href = `/produtos?busca=${encodeURIComponent(item.descricoes[0])}`;
  $("ultimo-preco").textContent = porUnidade(ultima.preco);
  $("ultimo-onde").textContent = onde(ultima);
  $("menor-preco").textContent = porUnidade(menor.preco);
  $("menor-onde").textContent = onde(menor);

  const [numero, unidade] = separarMedida(ultima.embalagem, item.unidade);
  $("preco-hoje").value = "";
  $("tamanho").value = numero;
  $("medida").replaceChildren(
    ...[item.unidade, MENORES[item.unidade]]
      .filter(Boolean)
      .map((opcao) => new Option(opcao, opcao, false, opcao === unidade)),
  );
  mostrarVeredito();
  mostrarHistorico(menor);
}

function mostrarVeredito() {
  const preco = lerNumero($("preco-hoje").value);
  const numero = lerNumero($("tamanho").value);
  $("veredito").hidden = !preco || !numero;
  if (!preco || !numero) return;

  const tamanho = $("medida").value === item.unidade ? numero : numero / 1000;
  const menor = menorCompra(item.compras).preco;
  const conta = comparar(preco, tamanho, item.compras[0].preco, menor);
  const porcentagem = conta.porcentagem.toLocaleString("pt-BR", {
    maximumFractionDigits: 1,
  });
  const titulos = {
    caro: `▲ ${porcentagem}% mais caro`,
    barato: `▼ ${porcentagem}% mais barato`,
    igual: "= Mesmo preço da última compra",
  };
  const sentido = conta.situacao === "caro" ? "a mais" : "a menos";
  const igual = conta.situacao === "igual";

  $("veredito").className = `veredito ${conta.situacao}`;
  $("veredito-titulo").textContent = titulos[conta.situacao];
  $("veredito-unidade").textContent = igual
    ? `Hoje: ${porUnidade(conta.hoje)}`
    : `Hoje: ${porUnidade(conta.hoje)}, ${reais(conta.porUnidade)} ${sentido}`;
  $("veredito-embalagem").textContent =
    igual || tamanho === 1
      ? ""
      : `Nesta embalagem: ${reais(conta.naEmbalagem)} ${sentido}`;
  $("veredito-menor").textContent = conta.recorde ? "É o menor preço até agora." : "";
}

function mostrarHistorico(menor) {
  $("titulo-historico").textContent = `Histórico (R$/${item.unidade})`;
  $("coluna-preco").textContent = `Por ${item.unidade}`;
  $("grafico").replaceChildren(...desenhar(menor));
  $("compras").replaceChildren(
    ...item.compras.map((compra) => {
      const linha = document.createElement("tr");
      linha.setAttribute("role", "row");
      const marca = compra === menor && item.compras.length > 1 ? "▼ menor " : "";
      const celulas = {
        data: dataCurta(compra.data),
        loja: compra.loja,
        embalagem: medida(compra.embalagem, item.unidade),
        pago: reais(compra.pago),
        "por-unidade": `${marca}${reais(compra.preco)}`,
      };
      for (const [classe, texto] of Object.entries(celulas)) {
        const celula = linha.insertCell();
        celula.setAttribute("role", "cell");
        celula.className = classe;
        celula.textContent = texto;
      }
      linha.classList.toggle("menor", Boolean(marca));
      return linha;
    }),
  );
}

function criarSvg(nome, atributos, texto = "") {
  const elemento = document.createElementNS("http://www.w3.org/2000/svg", nome);
  for (const [chave, valor] of Object.entries(atributos)) {
    elemento.setAttribute(chave, valor);
  }
  elemento.textContent = texto;
  return elemento;
}

// A tabela logo abaixo traz todos os valores; o gráfico só mostra a tendência.
function desenhar(menor) {
  if (item.compras.length < 2) return [];
  const [largura, altura] = [320, 130];
  const lugares = pontos(item.compras, largura, altura, 30);
  const svg = criarSvg("svg", {
    viewBox: `0 0 ${largura} ${altura}`,
    role: "img",
    "aria-label": `Preço por ${item.unidade} em cada compra; valores na tabela`,
  });
  svg.append(
    criarSvg("polyline", { points: lugares.map(({ x, y }) => `${x},${y}`).join(" ") }),
  );
  const ultima = item.compras[0];
  for (const { x, y, compra } of lugares) {
    const grupo = criarSvg("g", {});
    grupo.append(
      criarSvg("title", {}, `${onde(compra)}: ${porUnidade(compra.preco)}`),
      criarSvg("circle", { cx: x, cy: y, r: 14, class: "alvo" }),
      criarSvg("circle", { cx: x, cy: y, r: 4.5 }),
    );
    // Só a última compra e a menor têm rótulo, para os números não se sobreporem.
    if (compra === ultima || compra === menor) {
      const abaixo = compra === menor;
      grupo.append(
        criarSvg(
          "text",
          { x, y: abaixo ? y + 20 : y - 11, "text-anchor": "middle" },
          compra.preco.toLocaleString("pt-BR", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
          }),
        ),
      );
    }
    svg.append(grupo);
  }
  return [svg];
}

for (const id of ["preco-hoje", "tamanho", "medida"]) {
  $(id).addEventListener("input", mostrarVeredito);
}
// Ao tocar, seleciona o número antigo: basta digitar o novo por cima.
$("tamanho").addEventListener("focus", (evento) => evento.target.select());
$("hoje").addEventListener("submit", (evento) => {
  evento.preventDefault(); // "Concluir" no teclado só o fecha
  document.activeElement.blur();
});
