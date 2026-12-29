// Fotos dos produtos com código de barras ligado. Ficam guardadas no aparelho, para
// aparecer sem internet. Quem não tem foto continua com o desenho da categoria.
import { codigosDaCompra as acharCodigos, codigosDaLigacao } from "./codigo.js";

const CAIXA = "fotos-si5";
const INTERVALO = 2_000;
const ESPERA = 20_000;
const FALHAS_SEGUIDAS = 3; // sem sinal ou sem consultas no dia, não adianta insistir
const VALIDADE = 30 * 24 * 60 * 60 * 1000; // depois disso, procura de novo

const guardadas = new Map(); // código: { tem, em }
let ligacoes = {}; // código de barras: a ligação, como em acharLinha()
let baixando = false;

const endereco = (codigo) => `/fotos/${codigo}`;
const vencida = (codigo) => !(Date.now() - guardadas.get(codigo)?.em < VALIDADE);

// Lê uma vez o que já está no aparelho. Sem armazenamento, o site segue sem fotos.
const pronta = (async () => {
  try {
    const caixa = await caches.open(CAIXA);
    for (const pedido of await caixa.keys()) {
      const salva = await caixa.match(pedido);
      const codigo = new URL(pedido.url).pathname.split("/").pop();
      guardadas.set(codigo, { tem: salva.ok, em: Number(salva.headers.get("salva-em")) });
      atualizar(codigo);
    }
    return caixa;
  } catch {
    return null;
  }
})();

// Baixa e guarda, também quando não há foto, para não perguntar toda vez. Devolve false
// se não deu para saber.
async function baixar(codigo) {
  const caixa = await pronta;
  if (!caixa) return false;
  if (!vencida(codigo)) return true;
  try {
    const resposta = await fetch(endereco(codigo), {
      signal: AbortSignal.timeout(ESPERA),
    });
    if (resposta.redirected || !(resposta.ok || resposta.status === 404)) return false;
    const em = Date.now();
    const { status, ok: tem } = resposta;
    const headers = { "salva-em": String(em) };
    if (tem) headers["Content-Type"] = "image/webp";
    const foto = tem ? await resposta.blob() : null;
    await caixa.put(endereco(codigo), new Response(foto, { status, headers }));
    guardadas.set(codigo, { tem, em });
    atualizar(codigo);
    return true;
  } catch {
    return false;
  }
}

function desenhar(svg) {
  const codigo = svg.dataset.fotos.split(" ").find((c) => guardadas.get(c)?.tem);
  const atual = svg.nextElementSibling?.matches("img.foto") && svg.nextElementSibling;
  if (atual && atual.dataset.codigo === codigo) return;
  if (atual) atual.remove();
  if (!codigo) return;
  const foto = new Image();
  foto.className = "ilustra foto";
  foto.alt = ""; // o nome do produto está ao lado
  foto.dataset.codigo = codigo;
  foto.addEventListener("error", () => foto.remove());
  foto.src = endereco(codigo);
  svg.after(foto); // o estilo esconde o desenho que tem uma foto em seguida
}

function atualizar(codigo) {
  for (const svg of document.querySelectorAll(`[data-fotos~="${codigo}"]`)) desenhar(svg);
}

// Põe a foto no lugar do desenho, agora ou quando ela chegar. O desenho já precisa estar
// dentro de outro elemento.
export function mostrarFoto(svg, codigos) {
  svg.dataset.fotos = codigos.filter(Boolean).join(" ");
  desenhar(svg);
}

// Só a foto daquela embalagem: a de outra marca ou tamanho confundiria na prateleira.
export const codigosDaCompra = (item, compra) => acharCodigos(ligacoes, item, compra);
export const codigosDaLinha = ({ codigo, ligacao }) => [
  codigo,
  ...(ligacao ? codigosDaLigacao(ligacoes, ligacao) : []),
];

// Recebe os códigos ligados, como em /precos.json.
export function usarLigacoes(codigos) {
  ligacoes = codigos;
}

// Baixa aos poucos as fotos que faltam.
export async function baixarFotos() {
  if (baixando) return;
  baixando = true;
  await pronta;
  const falharam = new Set(); // ficam para a próxima atualização dos preços
  let seguidas = 0;
  while (seguidas < FALHAS_SEGUIDAS) {
    const falta = Object.keys(ligacoes).find((c) => vencida(c) && !falharam.has(c));
    if (!falta) break;
    if (await baixar(falta)) {
      seguidas = 0;
    } else {
      falharam.add(falta);
      seguidas += 1;
    }
    await new Promise((seguir) => setTimeout(seguir, INTERVALO));
  }
  baixando = false;
}

// O produto que está na mão não espera a fila.
export const baixarFoto = baixar;

export async function apagarFotos() {
  try {
    await caches.delete(CAIXA);
  } catch {
    // Sem armazenamento, não há o que apagar.
  }
}
