const $ = (id) => document.getElementById(id);
const CLASSES = { salva: "sucesso", conferir: "erro", repetida: "suave", erro: "erro" };

async function enviar(arquivo) {
  const dados = new FormData();
  dados.append("arquivo", arquivo);
  try {
    const resposta = await fetch("/importar", { method: "POST", body: dados });
    if (resposta.redirected) return location.assign("/entrar"); // acesso vencido
    if (resposta.status === 413) {
      return { situacao: "erro", mensagem: "Arquivo grande demais (máximo de 4 MB)." };
    }
    // Um erro inesperado do site não vem em JSON, e não é falta de internet.
    const resultado = await resposta.json().catch(() => ({}));
    if (resposta.ok) return resultado;
    return { situacao: "erro", mensagem: resultado.erro ?? "Erro no site. Tente de novo." };
  } catch {
    return { situacao: "erro", mensagem: "Falha no envio. Confira a internet." };
  }
}

function mostrar(arquivo, { situacao, mensagem, avisos = [], endereco }) {
  const linha = document.createElement("li");
  linha.className = CLASSES[situacao];
  const texto = situacao === "erro" ? `${arquivo.name}: ${mensagem}` : mensagem;
  linha.append([texto, ...avisos].join(" "), " ");
  if (endereco) {
    const link = document.createElement("a");
    link.href = endereco;
    link.textContent = situacao === "conferir" ? "Conferir" : "Abrir";
    linha.append(link);
  }
  $("enviados").prepend(linha);
}

$("arquivos").addEventListener("change", async (evento) => {
  const campo = evento.target;
  const arquivos = [...campo.files];
  campo.disabled = true;
  // Um por vez: o limite de tamanho vale por envio, e uma falha não afeta os outros.
  for (const [i, arquivo] of arquivos.entries()) {
    $("andamento").textContent = `Enviando ${i + 1} de ${arquivos.length}…`;
    const resultado = await enviar(arquivo);
    if (!resultado) return;
    mostrar(arquivo, resultado);
  }
  $("andamento").textContent = "Pronto.";
  campo.value = ""; // permite escolher o mesmo arquivo de novo
  campo.disabled = false;
});

for (const botao of document.querySelectorAll(".copiar button")) {
  botao.addEventListener("click", async () => {
    await navigator.clipboard.writeText(botao.previousElementSibling.textContent);
    botao.textContent = "Copiado";
    setTimeout(() => (botao.textContent = "Copiar"), 2000);
  });
}
