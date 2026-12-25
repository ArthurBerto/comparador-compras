// Mostra quanto tempo a página levou para abrir, medido pelo próprio navegador.
addEventListener("load", () => {
  setTimeout(() => {
    const [navegacao] = performance.getEntriesByType("navigation");
    const segundos = (navegacao.loadEventEnd / 1000).toLocaleString("pt-BR", {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    });
    document.getElementById("tempo-total").textContent = `${segundos} s`;
  });
});
