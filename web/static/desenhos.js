// Ilustração de cada categoria, em icones.svg. Uma categoria sem nome usa a etiqueta.
import { normalizar } from "./busca.js";

const SVG = "http://www.w3.org/2000/svg";

export function trocarIlustracao(svg, categoria) {
  const nome = normalizar(categoria || "sem categoria").replaceAll(" ", "-");
  svg.querySelector("use").setAttribute("href", `/static/icones.svg#${nome}`);
}

export function criarIlustracao(categoria) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("class", "ilustra");
  svg.setAttribute("aria-hidden", "true");
  svg.append(document.createElementNS(SVG, "use"));
  trocarIlustracao(svg, categoria);
  return svg;
}
