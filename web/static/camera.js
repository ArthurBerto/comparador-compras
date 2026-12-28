// Lê códigos de barras pela câmera. O Safari do iPhone não tem leitor próprio, então o
// ZXing (em static/zxing-*) roda no aparelho: nenhuma imagem é enviada.
const PASTA = "/static/zxing-3.1.9";
const OPCOES = { formats: ["EAN13", "EAN8", "UPCA"], maxNumberOfSymbols: 1 };
const INTERVALO = 100; // ms entre as leituras, para não esquentar o celular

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
export function ligarCamera(video, aoLer) {
  let ligada = true;
  let imagens = null;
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
      if (largura) {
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
        if (ligada && texto && texto === anterior) aoLer(texto);
        anterior = texto;
      }
      await new Promise((seguir) => setTimeout(seguir, INTERVALO));
    }
  };
  return { parar, pronta: comecar() };
}
