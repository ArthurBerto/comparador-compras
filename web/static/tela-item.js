import { MENORES, dataCurta, medida, reais, separarMedida } from "./busca.js";
import { criarIlustracao, trocarIlustracao } from "./desenhos.js";
import { codigosDaCompra, mostrarFoto } from "./fotos.js";
import {
  comparar,
  compararComExato,
  escolherMedidas,
  lerNumero,
  levado,
  menorCompra,
  mesmoTamanho,
  outrosExatos,
  pontos,
  porExato,
  precoPor,
} from "./preco.js";

const A_VISTA = 3; // marcas e tamanhos na tela; os outros aparecem com um toque
const $ = (id) => document.getElementById(id);
let item = null; // com as compras da marca e do tamanho escolhidos
let completo = null; // com todas as compras
let daEmbalagem = null; // a compra ligada ao código lido
let tamanhoMudou = false; // digitado, e não o da última compra

let medidas = null; // iguais para tudo na tela, para poder comparar

const tamanhoUnico = () => medidas.principal !== medidas.base;
// O preço em destaque: o da embalagem ou, se os tamanhos variam, o comparável.
const emDestaque = (preco) =>
  tamanhoUnico()
    ? reais(preco * medidas.principal)
    : precoPor(preco, medidas.base, item.unidade);
function detalhar(compra) {
  const tamanho = medida(compra.embalagem, item.unidade);
  if (tamanhoUnico()) {
    return `${tamanho} · ${precoPor(compra.preco, medidas.base, item.unidade)}`;
  }
  return mesmoTamanho(compra.embalagem, medidas.base)
    ? ""
    : `${reais(compra.pago)} por ${tamanho}`;
}
const onde = (compra) => `${dataCurta(compra.data)} · ${compra.loja}`;

// `lida` é a compra ligada ao código de barras, se o item foi aberto pela câmera.
export function mostrarItem(novo, lida) {
  completo = novo;
  item = novo;
  daEmbalagem = lida;
  tamanhoMudou = false;
  medidas = escolherMedidas(novo.compras, novo.unidade);
  $("item-nome").textContent = item.nome;
  $("item-categoria").textContent = item.categoria ?? "";
  trocarIlustracao(document.querySelector(".vitrine .ilustra"), item.categoria);
  $("item-descricoes").textContent = item.padronizado
    ? item.descricoes.join(", ")
    : "Ainda não padronizado: confira o tamanho, estimado pela descrição.";
  $("padronizar").hidden = item.padronizado;
  $("padronizar").href = `/produtos?busca=${encodeURIComponent(item.descricoes[0])}`;

  const { embalagem } = lida ?? item.compras[0];
  const [numero, unidade] = separarMedida(embalagem, item.unidade);
  $("preco-hoje").value = "";
  $("tamanho").value = numero;
  $("medida").replaceChildren(
    ...[item.unidade, MENORES[item.unidade]]
      .filter(Boolean)
      .map((opcao) => new Option(opcao, opcao, false, opcao === unidade)),
  );
  mostrarExatos();
  mostrarCompras();
  mostrarLida(lida);
}

// O que foi pago exatamente por esta embalagem, e o resto da tela só com ela.
function mostrarLida(lida) {
  $("lida").hidden = !lida;
  if (!lida) return;
  if (lida.nova) {
    $("lida-preco").textContent = "Você ainda não comprou este";
    $("lida-onde").textContent = "Digite o preço de hoje para comparar com o que você já comprou.";
    $("lida-descricao").textContent = [
      `${completo.nome} ${lida.marca}`,
      medida(lida.embalagem, completo.unidade),
    ].join(" · ");
    return;
  }
  $("lida-preco").textContent = `Você pagou ${reais(lida.pago)}`;
  $("lida-onde").textContent = onde(lida);
  $("lida-descricao").textContent = lida.descricao;
  const posicao = porExato(completo.compras).findIndex((e) => e.compras.includes(lida));
  if ($("por-exato").hidden) return;
  const opcao = $("exatos").children[posicao];
  opcao.hidden = false; // só esta: a lista toda afastaria o preço de hoje
  opcao.querySelector("button").click();
}

// A embalagem do código lido ou, com outra escolhida, a última comprada.
const compraNaTela = () =>
  (daEmbalagem?.nova && item === completo) || item.compras.includes(daEmbalagem)
    ? daEmbalagem
    : item.compras[0];

function mostrarCompras() {
  const [ultima] = item.compras;
  mostrarFoto(document.querySelector(".vitrine .ilustra"), codigosDaCompra(completo, compraNaTela()));
  const menor = menorCompra(item.compras, medidas.principal);
  $("ultimo-preco").textContent = emDestaque(ultima.preco);
  $("ultimo-detalhe").textContent = detalhar(ultima);
  $("ultimo-onde").textContent = onde(ultima);
  $("menor-preco").textContent = emDestaque(menor.preco);
  $("menor-detalhe").textContent = detalhar(menor);
  $("menor-onde").textContent = onde(menor);
  mostrarVeredito();
  mostrarHistorico(menor);
}

// Cada marca e tamanho, do mais barato ao mais caro. Tocar em um filtra o resto da tela;
// tocar de novo mostra tudo.
function mostrarExatos() {
  const exatos = porExato(completo.compras);
  $("por-exato").hidden = exatos.length < 2;
  $("exatos").replaceChildren(...exatos.map(criarExato));
  $("todos-os-exatos").hidden = exatos.length <= A_VISTA;
  $("todos-os-exatos").textContent = `Mostrar os ${exatos.length}`;
  for (const opcao of [...$("exatos").children].slice(A_VISTA)) opcao.hidden = true;
}

function criarExato({ marca, ultima, compras }, posicao) {
  const botao = document.createElement("button");
  botao.type = "button";
  botao.setAttribute("aria-pressed", "false");
  const escrever = (elemento, texto, classe = "") => {
    elemento.textContent = texto;
    elemento.className = classe;
    return elemento;
  };
  const criar = (nome) => document.createElement(nome);
  // Vendido por kg ou por litro, o preço já é o comparável.
  const { base } = medidas;
  const direto = mesmoTamanho(ultima.embalagem, 1);
  const repetido = direto || mesmoTamanho(ultima.embalagem, base);
  const comparavel = precoPor(ultima.preco, base, completo.unidade);
  const textos = criar("span");
  textos.append(
    escrever(criar("strong"), marca || "Sem marca"),
    escrever(
      criar("span"),
      `${medida(ultima.embalagem, completo.unidade)} · ${dataCurta(ultima.data)}`,
      "suave",
    ),
  );
  const valores = criar("span");
  valores.append(
    escrever(criar("strong"), direto ? comparavel : reais(ultima.pago)),
    escrever(criar("span"), repetido ? "" : comparavel, "suave"),
    escrever(criar("span"), posicao ? "" : "▼ mais barato", "mais-barato"),
  );
  const desenho = criarIlustracao(completo.categoria);
  botao.append(desenho, textos, valores);
  // A mesma embalagem pode ter descrições diferentes em cada loja.
  const codigos = compras.flatMap((compra) => codigosDaCompra(completo, compra));
  mostrarFoto(desenho, [...new Set(codigos)]);
  botao.addEventListener("click", () => {
    const escolher = botao.getAttribute("aria-pressed") === "false";
    item = escolher ? { ...completo, compras } : completo;
    for (const outro of $("exatos").querySelectorAll("button")) {
      outro.setAttribute("aria-pressed", String(escolher && outro === botao));
    }
    mostrarCompras();
  });
  const opcao = criar("li");
  opcao.append(botao);
  return opcao;
}

$("todos-os-exatos").addEventListener("click", () => {
  for (const opcao of $("exatos").children) opcao.hidden = false;
  $("todos-os-exatos").hidden = true;
});

// Em kg, L ou un, ou null se não for um número.
function lerEmbalagem() {
  const numero = lerNumero($("tamanho").value);
  return numero && $("medida").value !== item.unidade ? numero / 1000 : numero;
}

// O que vai para o carrinho: a embalagem do código lido ou a última da escolhida na lista.
export function itemNaTela() {
  const compra = compraNaTela();
  const tamanho = lerEmbalagem();
  return {
    item: completo,
    compra,
    preco: lerNumero($("preco-hoje").value),
    outroTamanho:
      tamanhoMudou && tamanho && !mesmoTamanho(tamanho, compra.embalagem) ? tamanho : null,
  };
}

function mostrarVeredito() {
  const preco = lerNumero($("preco-hoje").value);
  const tamanho = lerEmbalagem();
  $("veredito").hidden = !preco || !tamanho;
  if (!preco || !tamanho) return;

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
  // Embalagem igual à da última compra: basta o preço da prateleira.
  const quantidade = mesmoTamanho(tamanho, item.compras[0].embalagem)
    ? tamanho
    : medidas.base;
  const hoje = precoPor(conta.hoje, quantidade, item.unidade);

  $("veredito").className = `veredito ${conta.situacao}`;
  $("veredito-titulo").textContent = titulos[conta.situacao];
  $("veredito-unidade").textContent = igual
    ? `Hoje: ${hoje}`
    : `Hoje: ${hoje}, ${reais(conta.porUnidade * quantidade)} ${sentido}`;
  $("veredito-embalagem").textContent =
    igual || mesmoTamanho(tamanho, quantidade)
      ? ""
      : `Nesta embalagem: ${reais(conta.naEmbalagem)} ${sentido}`;
  $("veredito-menor").textContent = conta.recorde ? "É o menor preço até agora." : "";
  // Sem um código lido nem uma embalagem escolhida, não se sabe o que está na mão.
  const naMao = compraNaTela();
  const outras =
    item === completo && !daEmbalagem ? [] : outrosExatos(completo.compras, naMao);
  $("veredito-outras").replaceChildren(
    ...outras.map((outra) => {
      const linha = document.createElement("li");
      linha.textContent = compararComExato(outra, item.unidade, medidas.base, preco, tamanho);
      return linha;
    }),
  );
}

// O preço que completa o principal: por kg, L ou un ou, se os tamanhos variam, o da embalagem.
function detalharNoHistorico(compra) {
  if (tamanhoUnico()) return precoPor(compra.preco, medidas.base, item.unidade);
  return mesmoTamanho(compra.embalagem, medidas.base) ? "" : `${reais(compra.pago)} cada`;
}

function mostrarHistorico(menor) {
  const nome = (quantidade) =>
    quantidade === 1 ? item.unidade : medida(quantidade, item.unidade);
  $("titulo-historico").textContent = `Histórico (R$ por ${nome(medidas.principal)})`;
  $("coluna-preco").textContent = `Por ${nome(medidas.principal)}`;
  $("coluna-detalhe").textContent = tamanhoUnico() ? `Por ${nome(medidas.base)}` : "Embalagem";
  // Com todas as compras pelo mesmo preço, nenhuma é a menor.
  const preco = (compra) => reais(compra.preco * medidas.principal);
  const variou = item.compras.some((compra) => preco(compra) !== preco(menor));
  // Nos itens por peso, o preço por kg já é o principal: a coluna só o repetiria.
  const detalhes = item.compras.map(detalharNoHistorico);
  $("coluna-detalhe").hidden = !detalhes.some(Boolean);
  $("grafico").replaceChildren(...desenhar(menor));
  $("compras").replaceChildren(
    ...item.compras.map((compra, posicao) => {
      const linha = document.createElement("tr");
      linha.setAttribute("role", "row");
      const marca = compra === menor && variou ? "▼ menor " : "";
      const celulas = {
        data: dataCurta(compra.data),
        loja: compra.loja,
        embalagem: [compra.marca, levado(compra, item.unidade)]
          .filter(Boolean)
          .join(" · "),
        detalhe: detalhes[posicao],
        "por-unidade": `${marca}${tamanhoUnico() ? preco(compra) : emDestaque(compra.preco)}`,
        // Listas guardadas no aparelho antes desta coluna não têm o total.
        "total-pago": compra.total ? reais(compra.total) : "",
      };
      for (const [classe, texto] of Object.entries(celulas)) {
        const celula = linha.insertCell();
        celula.setAttribute("role", "cell");
        celula.className = classe;
        celula.textContent = texto;
        celula.hidden = classe === "detalhe" && $("coluna-detalhe").hidden;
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
  const lugares = pontos(item.compras, largura, altura, 30, medidas.principal);
  const svg = criarSvg("svg", {
    viewBox: `0 0 ${largura} ${altura}`,
    role: "img",
    "aria-label": `Preço por ${medida(medidas.principal, item.unidade)} em cada compra; valores na tabela`,
  });
  svg.append(
    criarSvg("polyline", { points: lugares.map(({ x, y }) => `${x},${y}`).join(" ") }),
  );
  const ultima = item.compras[0];
  for (const { x, y, compra } of lugares) {
    const grupo = criarSvg("g", {});
    grupo.append(
      criarSvg("title", {}, `${onde(compra)}: ${emDestaque(compra.preco)}`),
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
          (compra.preco * medidas.principal).toLocaleString("pt-BR", {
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
for (const id of ["tamanho", "medida"]) {
  $(id).addEventListener("input", () => (tamanhoMudou = true));
}
// Ao tocar, seleciona o número antigo: basta digitar o novo por cima.
$("tamanho").addEventListener("focus", (evento) => evento.target.select());
$("hoje").addEventListener("submit", (evento) => {
  evento.preventDefault(); // "Concluir" no teclado só o fecha
  document.activeElement.blur();
});
