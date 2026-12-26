// Trocar o mês já compara; o botão fica para quem está sem JavaScript.
const periodo = document.getElementById("periodo");
if (periodo) {
  periodo.querySelector("button").hidden = true;
  periodo.addEventListener("change", () => periodo.requestSubmit());
}
