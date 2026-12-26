// Ao escolher um produto que já existe, preenche a categoria dele.
const produtos = new Map(
  [...document.querySelectorAll("#nomes option")].map((opcao) => [
    opcao.value.toLowerCase(),
    opcao.dataset.categoria,
  ]),
);

for (const campo of document.querySelectorAll("[name=produto]")) {
  campo.addEventListener("change", () => {
    const categoria = produtos.get(campo.value.trim().toLowerCase());
    if (categoria) {
      campo.closest("fieldset").querySelector("[name=categoria]").value = categoria;
    }
  });
}
