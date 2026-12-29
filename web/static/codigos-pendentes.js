// Códigos ligados neste aparelho e ainda não confirmados pelo site. Sem sinal no
// mercado, a ligação já vale aqui e é enviada quando a internet voltar.
import { normalizar } from "./busca.js";

const CHAVE = "codigos-pendentes";
const ESPERA = 10_000;

export function lerPendentes() {
  try {
    return JSON.parse(localStorage.getItem(CHAVE)) ?? {};
  } catch {
    return {};
  }
}

function gravar(pendentes) {
  try {
    localStorage.setItem(CHAVE, JSON.stringify(pendentes));
  } catch {
    // Sem armazenamento, a ligação só vale se for enviada agora.
  }
}

export const guardarPendente = (codigo, ligacao) =>
  gravar({ ...lerPendentes(), [codigo]: ligacao });

// O site pode acertar a grafia da marca: "prato fino" volta como "Prato Fino".
const mesma = (a, b) =>
  a?.length === 3 ? normalizar(String(a)) === normalizar(String(b)) : String(a) === String(b);

// Só esquece o que já veio de volta na lista do site: a cópia usada sem internet é ela.
export function esquecerConfirmados(codigos) {
  const restantes = Object.entries(lerPendentes()).filter(
    ([codigo, ligacao]) => !mesma(codigos[codigo], ligacao),
  );
  gravar(Object.fromEntries(restantes));
}

export const apagarPendentes = () => gravar({});

// Devolve null se deu certo ou o motivo. Enviar duas vezes não causa problema.
export async function enviar(codigo, ligacao) {
  const [endereco, campos] =
    ligacao.length === 3
      ? ["/codigos/tipo", { produto: ligacao[0], marca: ligacao[1], tamanho: ligacao[2] }]
      : ["/codigos", { descricao: ligacao[0], unidade: ligacao[1] }];
  try {
    const resposta = await fetch(endereco, {
      method: "POST",
      body: new URLSearchParams({ codigo, ...campos }),
      signal: AbortSignal.timeout(ESPERA),
    });
    if (resposta.redirected) return "O acesso deste aparelho venceu.";
    if (resposta.ok) return null;
    const { erro } = await resposta.json();
    if (resposta.status === 422) {
      // O site recusou: insistir não adianta.
      const { [codigo]: _, ...restantes } = lerPendentes();
      gravar(restantes);
    }
    return erro ?? "O site recusou este código.";
  } catch {
    return "Sem internet ou sinal fraco.";
  }
}

export async function enviarPendentes() {
  for (const [codigo, ligacao] of Object.entries(lerPendentes())) {
    if (await enviar(codigo, ligacao)) return; // tenta de novo na próxima vez
  }
}
