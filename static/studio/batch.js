(() => {
  "use strict";
  const form = document.querySelector("#st-batch");
  if (!form) return;
  const files = form.querySelector("#id_images");
  const drop = form.querySelector(".batch-drop");
  const items = form.querySelector("#batch-items");
  const template = form.querySelector("#batch-card");
  const error = form.querySelector("#batch-error");
  const count = form.querySelector("#batch-count");
  const size = form.querySelector("#batch-size");
  const submit = form.querySelector('[type="submit"]');
  const entries = [];
  const mb = 1024 * 1024;
  const digits = n => n.toLocaleString("ar-EG");
  const reserved = JSON.parse(document.getElementById("batch-existing").textContent)
    .flatMap(row => row.slice(2).map(option => option[0].trim().toLowerCase()));

  files.accept = ".png,.jpeg,.jpg,.webp,.svg";
  files.setAttribute("aria-describedby", "batch-limits batch-error");
  function report(text = "") {
    error.textContent = text;
    error.hidden = !text;
  }
  function checkFile(file) {
    if (!file.size || !/\.(png|webp|jpe?g|svg)$/i.test(file.name))
      return "اختر صورة بصيغة PNG أو JPEG أو WebP أو SVG.";
    const svg = /\.svg$/i.test(file.name);
    if (file.size > (svg ? 1 : 5) * mb)
      return svg ? "حجم ملف SVG أكبر من ميغابايت واحد." : "حجم الصورة أكبر من ٥ ميغابايت.";
    return "";
  }
  function selected() {
    return entries.flatMap(({file, card}) => [
      file, ...Array.from(card.querySelectorAll('input[type="file"]'), el => el.files[0]).filter(Boolean)
    ]);
  }
  function bytes(images) {
    return images.reduce((total, image) => total + image.size, 0);
  }
  function limits(images) {
    if (images.length > 200) return "قسّم الصور على دفعتين. الحد الأقصى ٢٠٠ ملف مع النسخ المخصّصة.";
    if (bytes(images) > 36 * mb) return "يتجاوز إجمالي الملفات ٣٦ ميغابايت. قسّم الصور على دفعات أصغر.";
    return "";
  }
  function assign(input, list) {
    const transfer = new DataTransfer();
    list.forEach(file => transfer.items.add(file));
    input.files = transfer.files;
  }
  function clearNameErrors() {
    items.querySelectorAll("[data-label]").forEach(field => field.setCustomValidity(""));
  }
  function sync() {
    clearNameErrors();
    assign(files, entries.map(entry => entry.file));
    const images = selected();
    count.textContent = entries.length ? "عدد الرموز " + digits(entries.length) + " من ٢٠" : "لم تُحدّد ملفات بعد";
    size.textContent = images.length
      ? "إجمالي الملفات " + digits(images.length) + " · " + digits(Math.ceil(bytes(images) / mb * 100) / 100) + " م.ب."
      : "";
    entries.forEach(({card}, index) => {
      const number = digits(index + 1);
      const text = card.querySelector("[data-label]");
      text.name = "label_" + index;
      text.setAttribute("aria-label", "اسم الرمز " + number);
      card.querySelector("[data-remove]").setAttribute("aria-label", "إزالة الرمز " + number);
      let changed = 0;
      card.querySelectorAll('input[type="file"]').forEach(field => {
        field.name = field.hasAttribute("data-night")
          ? "dark_" + index
          : "override_" + index + "_" + field.dataset.styleKey;
        changed += field.files.length;
      });
      card.querySelector("[data-custom]").textContent = changed ? "ملفات مخصّصة " + digits(changed) : "";
    });
    submit.disabled = !entries.length;
    submit.textContent = entries.length === 1 ? "إضافة الرمز" : "إضافة الرموز";
  }
  function suggest(file) {
    const stem = file.name.replace(/\.[^.]+$/, "").replace(/[<>&"'_\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g, " ")
      .replace(/\s+/g," ").trim().slice(0, 62) || "رمز";
    const taken = new Set([...reserved, ...entries.map(e => e.card.querySelector("[data-label]").value.trim().toLowerCase())]);
    let value = stem;
    for (let i = 2; taken.has(value.toLowerCase()); ++i) value = stem + " " + digits(i);
    return value;
  }
  function add(file) {
    const card = template.content.firstElementChild.cloneNode(true);
    const main = URL.createObjectURL(file);
    const entry = {file, card};
    const label = card.querySelector("[data-label]");
    label.value = suggest(file);
    label.addEventListener("input", clearNameErrors);
    const preview = card.querySelector(".batch-thumb");
    preview.alt = file.name;
    preview.src = main;
    card.querySelectorAll(".batch-variant").forEach(row => {
      const image = row.querySelector("img");
      const input = row.querySelector("input");
      const clear = row.querySelector("button");
      const description = row.querySelector("label strong").textContent;
      clear.setAttribute("aria-label", "إلغاء تخصيص " + description);
      image.src = main;
      let previous = null;
      input.onchange = () => {
        const picked = input.files[0];
        const issue = picked && (checkFile(picked) || limits(selected()));
        if (issue) {
          assign(input, previous ? [previous] : []);
          report(picked.name + " — " + issue);
          return;
        }
        if (previous) URL.revokeObjectURL(image.src);
        image.src = picked ? URL.createObjectURL(picked) : main;
        previous = picked;
        row.querySelector("label span").textContent = picked ? "تغيير الصورة" : "اختيار صورة";
        clear.hidden = !picked;
        report();
        sync();
      };
      clear.onclick = () => {
        input.value = "";
        input.onchange();
        input.focus();
      };
    });
    card.querySelector("[data-remove]").onclick = () => {
      const index = entries.indexOf(entry);
      entries.splice(index, 1);
      new Set(Array.from(card.querySelectorAll("img"), image => image.src)).forEach(url => URL.revokeObjectURL(url));
      card.remove();
      report();
      sync();
      (entries[Math.min(index, entries.length - 1)]?.card.querySelector("[data-remove]") || files).focus();
    };
    entries.push(entry);
    items.append(card);
  }
  function receive(list) {
    const incoming = Array.from(list);
    if (entries.length + incoming.length > 20) {
      report("يمكن إضافة ٢٠ رمزًا في كل دفعة.");
    } else {
      const invalid = incoming.find(file => checkFile(file));
      const issue = invalid ? invalid.name + " — " + checkFile(invalid) : limits([...selected(), ...incoming]);
      report(issue);
      if (!issue) incoming.forEach(add);
    }
    sync();
  }
  files.addEventListener("change", () => receive(files.files));
  drop.addEventListener("dragover", event => {
    event.preventDefault();
    drop.classList.add("is-over");
  });
  drop.addEventListener("dragleave", event => {
    if (!drop.contains(event.relatedTarget)) drop.classList.remove("is-over");
  });
  drop.addEventListener("drop", event => {
    event.preventDefault();
    drop.classList.remove("is-over");
    receive(event.dataTransfer.files);
  });
  form.addEventListener("submit", event => {
    const taken = new Set(reserved);
    for (const {card} of entries) {
      const label = card.querySelector("[data-label]");
      const value = label.value.trim().toLowerCase();
      const problem = !value ? "أدخل اسم الرمز." : taken.has(value)
        ? "يوجد رمز بهذا الاسم. اختر اسمًا مميّزًا." : /[<>&"'\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/.test(value)
        ? "استخدم اسمًا من دون أقواس زاوية أو علامات اقتباس أو علامة العطف اللاتينية." : "";
      if (problem) {
        event.preventDefault();
        label.setCustomValidity(problem);
        label.reportValidity();
        return;
      }
      taken.add(value);
    }
  });
  // Keep empty per-style controls out of the multipart submission.
  form.addEventListener("formdata", event => {
    items.querySelectorAll('input[type="file"]').forEach(field => {
      if (!field.files.length) event.formData.delete(field.name);
    });
  });
  if (files.files.length) receive(files.files);
  else sync();
})();
