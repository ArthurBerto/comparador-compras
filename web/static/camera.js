// Lê códigos de barras pela câmera. O Safari do iPhone não tem leitor próprio, então o
// ZXing (em static/zxing-*) roda no aparelho: nenhuma imagem é enviada.
const PASTA = "/static/zxing-3.1.9";
const OPCOES = { formats: ["EAN13", "EAN8", "UPCA"], maxNumberOfSymbols: 1 };
const INTERVALO = 100; // ms entre as leituras, para não esquentar o celular
const SUMIU = 1_500; // ms sem ver o código para aceitá-lo de novo depois da pausa

let leitor = null;

// Baixado só no primeiro uso, para não atrasar a busca.
export function carregarLeitor() {
  leitor ??= import(`${PASTA}/reader/index.js`)
    .then(async (zxing) => {
      await zxing.prepareZXingModule({
        overrides: { locateFile: (nome) => `${PASTA}/reader/${nome}` },
        fireImmediately: true,
      });
      return zxing;
    })
    .catch((erro) => {
      leitor = null; // permite tentar de novo
      throw erro;
    });
  return leitor;
}

// Chama aoLer(texto) a cada código visto em duas leituras seguidas, até parar().
// Entre um produto e outro, pausar() mantém a câmera ligada: abrir de novo demora e pode
// fazer o iPhone pedir a permissão outra vez.
export function ligarCamera(video, aoLer) {
  let ligada = true;
  let imagens = null;
  let pausada = false;
  let ultimo = null; // o último código entregue
  let ignorado = null; // o que acabou de ser lido e ainda pode estar na frente da câmera
  let vistoEm = 0;
  const parar = () => {
    ligada = false;
    imagens?.getTracks().forEach((trilha) => trilha.stop());
    video.srcObject = null;
  };
  const comecar = async () => {
    const [zxing, recebidas] = await Promise.all([
      carregarLeitor(),
      navigator.mediaDevices
        .getUserMedia({
          audio: false,
          video: {
            facingMode: "environment",
            width: { ideal: 1280 },
            height: { ideal: 720 },
          },
        })
        .then((novas) => {
          imagens = novas;
          if (!ligada) parar(); // fechou enquanto o celular pedia a permissão
          return novas;
        }),
    ]);
    if (!ligada) return;
    video.srcObject = recebidas;
    await video.play();

    const tela = document.createElement("canvas");
    const desenho = tela.getContext("2d", { willReadFrequently: true });
    let anterior = null;
    while (ligada) {
      const { videoWidth: largura, videoHeight: altura } = video;
      if (largura && !pausada) {
        // Lê só o que aparece na tela (4:3, no centro), e não o produto ao lado.
        tela.width = Math.round(Math.min(largura, (altura * 4) / 3));
        tela.height = Math.round((tela.width * 3) / 4);
        desenho.drawImage(
          video,
          (tela.width - largura) / 2,
          (tela.height - altura) / 2,
        );
        const imagem = desenho.getImageData(0, 0, tela.width, tela.height);
        const [achado] = await zxing.readBarcodes(imagem, OPCOES);
        const texto = achado?.text ?? null;
        if (texto && texto === ignorado) {
          vistoEm = Date.now();
        } else if (texto || Date.now() - vistoEm > SUMIU) {
          ignorado = null;
        }
        if (ligada && !pausada && texto && texto === anterior && texto !== ignorado) {
          ultimo = texto;
          aoLer(texto);
        }
        anterior = texto;
      }
      await new Promise((seguir) => setTimeout(seguir, INTERVALO));
    }
  };
  const pausar = () => (pausada = true);
  // Devolve false se o celular desligou a câmera: é preciso ligar de novo.
  const continuar = () => {
    if (!imagens?.getTracks().every((trilha) => trilha.readyState === "live")) return false;
    ignorado = ultimo;
    vistoEm = Date.now();
    pausada = false;
    video.play().catch(() => {}); // o Safari para o vídeo enquanto ele está escondido
    return true;
  };
  return { parar, pausar, continuar, pronta: comecar() };
}
