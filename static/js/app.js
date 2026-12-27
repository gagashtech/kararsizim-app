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

// Paylaş: telefonda paylaşım menüsü, diğerlerinde bağlantıyı kopyalar.
(function () {
  if (!navigator.share && !navigator.clipboard) return;
  document.querySelectorAll(".share").forEach((button) => {
    button.hidden = false;
    button.addEventListener("click", async () => {
      const url = new URL(button.dataset.url, location.origin).href;
      try {
        if (navigator.share) {
          await navigator.share({ title: button.dataset.title, url });
        } else {
          await navigator.clipboard.writeText(url);
          button.closest(".poll").querySelector(".poll-status").textContent = "Bağlantı kopyalandı.";
        }
      } catch (error) {
        // Paylaşım penceresi kapatıldı; yapılacak bir şey yok.
      }
    });
  });
})();

// Sayfa yenilenmeden oylama. JavaScript yoksa form normal şekilde gönderilir.
(function () {
  function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function showResults(card, form, data) {
    const results = new Map(data.options.map((option) => [String(option.id), option]));
    const list = form.querySelector(".options");
    list.querySelectorAll(".option").forEach((button) => {
      const result = results.get(button.dataset.id);
      if (!result) return;
      const box = element("div", button.className);
      box.classList.remove("is-loading");
      box.classList.add("has-results", "animate");
      const fill = element("span", "option-fill");
      fill.style.width = result.percent + "%";
      fill.setAttribute("aria-hidden", "true");
      box.append(fill, button.querySelector(".option-text"));
      if (result.id === data.chosen) {
        box.classList.add("is-mine");
        box.append(element("span", "option-mine", "✓ Senin seçimin"));
      }
      box.append(element("span", "option-result", "%" + result.percent + " · " + result.votes + " oy"));
      button.replaceWith(box);
    });
    form.replaceWith(list);
    const total = card.querySelector(".poll-total");
    total.textContent = "Toplam " + data.total + " oy";
    total.hidden = false;
    if (data.closed) card.querySelector(".poll-left").textContent = "Süresi doldu";
  }

  document.addEventListener("submit", async (event) => {
    const form = event.target.closest(".vote-form");
    if (!form || !event.submitter) return;
    event.preventDefault();

    const card = form.closest(".poll");
    const status = card.querySelector(".poll-status");
    const buttons = form.querySelectorAll("button");
    const body = new FormData(form);
    body.set("option", event.submitter.value);
    buttons.forEach((button) => (button.disabled = true));
    event.submitter.classList.add("is-loading");
    status.textContent = "Gönderiliyor…";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body,
        headers: { Accept: "application/json" },
      });
      if (!response.ok) throw new Error(response.status);
      const data = await response.json();
      showResults(card, form, data);
      status.textContent = data.message || "Oyunu kaydettik.";
      status.focus({ preventScroll: true });
    } catch (error) {
      status.textContent = "Oyunu gönderemedik. Sayfayı yenileyip tekrar dene.";
      buttons.forEach((button) => (button.disabled = false));
      event.submitter.classList.remove("is-loading");
    }
  });
})();

// Diğer formlarda yükleniyor durumu; ikinci kez gönderilmesini de engeller.
(function () {
  document.addEventListener("submit", (event) => {
    const button = event.submitter;
    if (event.defaultPrevented || !button || !button.classList.contains("button")) return;
    if (button.getAttribute("aria-busy") === "true") {
      event.preventDefault();
      return;
    }
    button.setAttribute("aria-busy", "true");
    button.dataset.label = button.textContent;
    button.textContent = "Bekle…";
  });

  // Geri tuşuyla dönünce düğme eski haline gelsin.
  window.addEventListener("pageshow", () => {
    document.querySelectorAll("[aria-busy='true']").forEach((button) => {
      button.removeAttribute("aria-busy");
      button.textContent = button.dataset.label;
    });
  });
})();
