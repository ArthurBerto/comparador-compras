// Service worker: abre o site com os arquivos guardados no aparelho.
// A versão muda quando qualquer arquivo do site muda. Cada versão é guardada inteira,
// para nunca misturar uma página nova com um script antigo.
const CAIXA = "site-{{ versao }}";
const ARQUIVOS = {{ arquivos | tojson }};
// O leitor de códigos de barras é grande e quase nunca muda: tem a própria caixa.
const CAIXA_DO_LEITOR = "leitor-{{ leitor }}";
const LEITOR = {{ arquivos_do_leitor | tojson }};
// Quem baixa e guarda as fotos é a página, em fotos.js.
const CAIXA_DAS_FOTOS = "fotos-si5";

async function guardar(endereco) {
  const resposta = await fetch(endereco, { cache: "reload" });
  // Sem acesso, o site desvia para o login, que não pode ser guardado no lugar da busca.
  if (!resposta.ok || resposta.redirected) throw new Error(`Falha em ${endereco}`);
  const caixa = await caches.open(CAIXA);
  await caixa.put(endereco, resposta);
}

// Entrega o arquivo guardado ou baixa e guarda.
async function doLeitor(endereco) {
  const caixa = await caches.open(CAIXA_DO_LEITOR);
  const salvo = await caixa.match(endereco);
  if (salvo) return salvo;
  const resposta = await fetch(endereco);
  if (resposta.ok) await caixa.put(endereco, resposta.clone());
  return resposta;
}

async function daFoto(request) {
  const caixa = await caches.open(CAIXA_DAS_FOTOS);
  return (await caixa.match(new URL(request.url).pathname)) ?? fetch(request);
}

async function apagarVersoesAntigas() {
  for (const nome of await caches.keys()) {
    const antiga =
      nome === "fotos" || // as do Open Food Facts, usadas até dezembro de 2026
      (nome.startsWith("site-") && nome !== CAIXA) ||
      (nome.startsWith("leitor-") && nome !== CAIXA_DO_LEITOR);
    if (antiga) await caches.delete(nome);
  }
  await clients.claim();
}

async function daCaixa(endereco) {
  const caixa = await caches.open(CAIXA);
  return caixa.match(endereco);
}

self.addEventListener("install", (evento) => {
  skipWaiting();
  evento.waitUntil(Promise.all(ARQUIVOS.map(guardar)));
  // Se o leitor falhar, a busca continua valendo, e ele é baixado no primeiro uso.
  evento.waitUntil(Promise.all(LEITOR.map(doLeitor)).catch(() => {}));
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(apagarVersoesAntigas());
});

self.addEventListener("fetch", (evento) => {
  const { request } = evento;
  const { origin, pathname } = new URL(request.url);
  if (request.method !== "GET" || origin !== location.origin) return;

  if (ARQUIVOS.includes(pathname)) {
    evento.respondWith(daCaixa(pathname).then((salvo) => salvo ?? fetch(request)));
  } else if (LEITOR.includes(pathname)) {
    evento.respondWith(doLeitor(pathname));
  } else if (pathname.startsWith("/fotos/") && request.destination === "image") {
    evento.respondWith(daFoto(request));
  } else if (request.mode === "navigate") {
    evento.respondWith(
      fetch(request).catch(async () => (await daCaixa("/sem-internet")) ?? Response.error()),
    );
  }
});
