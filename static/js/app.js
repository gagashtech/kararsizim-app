// Anket formu: 2 seçenek kutusuyla açılır, 5'e kadar eklenir.
(function () {
  const fields = document.querySelector(".option-fields");
  if (!fields) return;

  const min = Number(fields.dataset.min);
  const max = Number(fields.dataset.max);
  const addButton = fields.querySelector(".add-option");
  const rows = () => fields.querySelectorAll(".option-row");
  const template = rows()[0].cloneNode(true);

  function refresh() {
    const all = rows();
    all.forEach((row, index) => {
      const number = index + 1;
      const input = row.querySelector("input");
      const label = row.querySelector("label");
      const remove = row.querySelector(".remove-option");
      input.id = "id_option_" + number;
      label.htmlFor = input.id;
      label.textContent = "Seçenek " + number;
      remove.setAttribute("aria-label", number + ". seçeneği kaldır");
      remove.hidden = all.length <= min;
    });
    addButton.hidden = all.length >= max;
  }

  // Sondaki boş kutuları kaldır; yazılmış metinlere dokunma.
  for (let i = rows().length - 1; i >= min; i--) {
    if (rows()[i].querySelector("input").value) break;
    rows()[i].remove();
  }

  addButton.addEventListener("click", () => {
    const row = template.cloneNode(true);
    row.querySelector("input").value = "";
    addButton.before(row);
    refresh();
    row.querySelector("input").focus();
  });

  fields.addEventListener("click", (event) => {
    const button = event.target.closest(".remove-option");
    if (!button || rows().length <= min) return;
    button.closest(".option-row").remove();
    refresh();
    // Klavye odağı kaybolmasın.
    rows()[rows().length - 1].querySelector("input").focus();
  });

  refresh();
})();
