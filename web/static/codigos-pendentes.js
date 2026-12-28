// Códigos ligados neste aparelho e ainda não confirmados pelo site. Sem sinal no
// mercado, a ligação já vale aqui e é enviada quando a internet voltar.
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

// Só esquece o que já veio de volta na lista do site: a cópia usada sem internet é ela.
export function esquecerConfirmados(codigos) {
  const restantes = Object.entries(lerPendentes()).filter(
    ([codigo, ligacao]) => String(codigos[codigo]) !== String(ligacao),
  );
  gravar(Object.fromEntries(restantes));
}

export const apagarPendentes = () => gravar({});

// Devolve null se deu certo ou o motivo. Enviar duas vezes não causa problema.
export async function enviar(codigo, [descricao, unidade]) {
  try {
    const resposta = await fetch("/codigos", {
      method: "POST",
      body: new URLSearchParams({ codigo, descricao, unidade }),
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
    return erro;
  } catch {
    return "Sem internet ou sinal fraco.";
  }
}

export async function enviarPendentes() {
  for (const [codigo, ligacao] of Object.entries(lerPendentes())) {
    if (await enviar(codigo, ligacao)) return; // tenta de novo na próxima vez
  }
}
