// Última lista de preços, guardada no aparelho para abrir sem internet.
// Uma falha aqui (navegação anônima, sem espaço) nunca impede o uso com internet.
const CAIXA = "precos";
const ENDERECO = "/precos.json";

export async function lerCopia() {
  try {
    const caixa = await caches.open(CAIXA);
    const salva = await caixa.match(ENDERECO);
    if (!salva) return null;
    return { texto: await salva.text(), salvaEm: Number(salva.headers.get("salva-em")) };
  } catch {
    return null;
  }
}

export async function guardarCopia(texto) {
  try {
    const caixa = await caches.open(CAIXA);
    await caixa.put(
      ENDERECO,
      new Response(texto, { headers: { "salva-em": String(Date.now()) } }),
    );
  } catch {
    // Segue sem a cópia.
  }
}

export async function apagarCopia() {
  try {
    await caches.delete(CAIXA);
  } catch {
    // Sem armazenamento, não há o que apagar.
  }
}
