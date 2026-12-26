// Service worker: abre o site com os arquivos guardados no aparelho.
// A versão muda quando qualquer arquivo do site muda. Cada versão é guardada inteira,
// para nunca misturar uma página nova com um script antigo.
const CAIXA = "site-{{ versao }}";
const ARQUIVOS = {{ arquivos | tojson }};

async function guardar(endereco) {
  const resposta = await fetch(endereco, { cache: "reload" });
  // Sem acesso, o site desvia para o login, que não pode ser guardado no lugar da busca.
  if (!resposta.ok || resposta.redirected) throw new Error(`Falha em ${endereco}`);
  const caixa = await caches.open(CAIXA);
  await caixa.put(endereco, resposta);
}

async function apagarVersoesAntigas() {
  for (const nome of await caches.keys()) {
    if (nome.startsWith("site-") && nome !== CAIXA) await caches.delete(nome);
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
  } else if (request.mode === "navigate") {
    evento.respondWith(
      fetch(request).catch(async () => (await daCaixa("/sem-internet")) ?? Response.error()),
    );
  }
});
