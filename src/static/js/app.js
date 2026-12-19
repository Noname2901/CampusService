/* CampusService: жалпы интерфейс мінез-құлқы. JavaScript-сіз де беттер жұмыс істейді. */
(function () {
  "use strict";

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  document.documentElement.classList.add("js");

  // iOS Safari-де :active күйі тек touch тыңдаушысы болғанда іске қосылады.
  document.addEventListener("touchstart", function () {}, { passive: true });

  // Батырманы басқанда толқын (ripple) әсері.
  document.addEventListener("pointerdown", function (event) {
    if (reduceMotion.matches) return;
    var button = event.target.closest(".btn");
    if (!button || button.disabled) return;
    var rect = button.getBoundingClientRect();
    var size = Math.max(rect.width, rect.height) * 2;
    var ripple = document.createElement("span");
    ripple.className = "ripple";
    ripple.style.width = ripple.style.height = size + "px";
    ripple.style.left = event.clientX - rect.left - size / 2 + "px";
    ripple.style.top = event.clientY - rect.top - size / 2 + "px";
    button.appendChild(ripple);
    ripple.addEventListener("animationend", function () {
      ripple.remove();
    });
  });

  // ---------- Телефондағы бүйірлік мәзір ----------
  var sidebar = document.querySelector("[data-sidebar]");
  var opener = document.querySelector("[data-sidebar-open]");
  var backdrop = document.querySelector(".sidebar-backdrop");
  var mobile = window.matchMedia("(max-width: 1023px)");

  function setMenu(open) {
    if (!sidebar || !opener) return;
    sidebar.classList.toggle("is-open", open);
    document.body.classList.toggle("menu-open", open);
    opener.setAttribute("aria-expanded", open ? "true" : "false");
    if (backdrop) {
      if (open) {
        backdrop.hidden = false;
        requestAnimationFrame(function () { backdrop.classList.add("is-visible"); });
      } else {
        backdrop.classList.remove("is-visible");
        window.setTimeout(function () { if (!sidebar.classList.contains("is-open")) backdrop.hidden = true; }, reduceMotion.matches ? 0 : 220);
      }
    }
    if (open) {
      var first = sidebar.querySelector("[aria-current='page']") || sidebar.querySelector("a, button");
      if (first) first.focus({ preventScroll: true });
    } else if (mobile.matches) {
      opener.focus({ preventScroll: true });
    }
  }

  if (sidebar && opener) {
    opener.addEventListener("click", function () { setMenu(!sidebar.classList.contains("is-open")); });
    document.querySelectorAll("[data-sidebar-close]").forEach(function (el) {
      el.addEventListener("click", function () { setMenu(false); });
    });
    sidebar.addEventListener("click", function (event) {
      if (event.target.closest("a") && mobile.matches) setMenu(false);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && sidebar.classList.contains("is-open")) setMenu(false);
    });
    // Экран кеңейсе, мәзір күйі тазаланады.
    mobile.addEventListener("change", function () { setMenu(false); });
  }

  // ---------- Профиль мәзірі: сыртқа басқанда немесе Esc арқылы жабылады ----------
  document.addEventListener("click", function (event) {
    document.querySelectorAll("details[data-dropdown][open]").forEach(function (menu) {
      if (!menu.contains(event.target)) menu.removeAttribute("open");
    });
  });
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    document.querySelectorAll("details[data-dropdown][open]").forEach(function (menu) {
      menu.removeAttribute("open");
      menu.querySelector("summary").focus();
    });
  });

  // Аудитория таңдау: корпус не қабат өзгерсе, форма бірден жіберіледі.
  document.addEventListener("change", function (event) {
    var select = event.target;
    if (!select.matches("select[data-autosubmit]")) return;
    var form = select.form;
    if (select.hasAttribute("data-refresh")) {
      // POST форма: тізімдерді жаңарту, өтінім жасалмайды, енгізілген мәтін сақталады.
      var flag = document.createElement("input");
      flag.type = "hidden";
      flag.name = "refresh";
      flag.value = "1";
      form.appendChild(flag);
    }
    (select.dataset.resets || "").split(" ").forEach(function (name) {
      if (!name) return;
      var field = form.elements[name];
      if (field) field.disabled = true;
    });
    form.submit();
  });
})();

// Қайтарылмайтын әрекет алдында растау (мысалы, аватарды жою). JavaScript-сіз форма әдеттегідей жіберіледі.
document.addEventListener("submit", function (event) {
  var form = event.target;
  var question = form && form.getAttribute && form.getAttribute("data-confirm");
  if (question && !window.confirm(question)) event.preventDefault();
});

// ---------- Профиль: аватарды сақтағанға дейін алдын ала көру ----------
// JavaScript-сіз форма әдеттегідей жұмыс істейді: «Сақтау» батырмасы әрқашан көрінеді.
(function () {
  "use strict";
  var form = document.querySelector("[data-avatar-form]");
  if (!form) return;
  var input = form.querySelector("[data-avatar-input]");
  var preview = form.querySelector("[data-avatar-preview]");
  var confirmBox = form.querySelector("[data-avatar-confirm]");
  var nameLine = form.querySelector("[data-avatar-name]");
  var cancel = form.querySelector("[data-avatar-cancel]");
  var original = preview.innerHTML;
  var objectUrl = null;

  function reset() {
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = null;
    input.value = "";
    preview.innerHTML = original;
    nameLine.textContent = "";
    confirmBox.hidden = true;
    cancel.hidden = true;
  }

  confirmBox.hidden = true;

  input.addEventListener("change", function () {
    var file = input.files && input.files[0];
    if (!file) {
      reset();
      return;
    }
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = URL.createObjectURL(file);
    var img = document.createElement("img");
    img.src = objectUrl;
    img.alt = "";
    img.width = img.height = 96;
    var circle = document.createElement("span");
    circle.className = "avatar avatar-xl";
    circle.setAttribute("aria-hidden", "true");
    circle.appendChild(img);
    preview.replaceChildren(circle);
    nameLine.textContent = file.name;
    confirmBox.hidden = false;
    cancel.hidden = false;
  });

  cancel.addEventListener("click", function () {
    reset();
    form.querySelector(".avatar-pick").focus();
  });
})();

// ---------- Email растау: «Жаңа код жіберу» батырмасы күту уақыты біткенде қосылады ----------
(function () {
  "use strict";
  var note = document.querySelector("[data-resend-wait]");
  var button = document.querySelector("[data-resend-button]");
  if (!note || !button) return;
  var left = parseInt(note.getAttribute("data-resend-wait"), 10) || 0;
  var timer = window.setInterval(function () {
    left -= 1;
    if (left <= 0) {
      window.clearInterval(timer);
      note.hidden = true;
      button.disabled = false;
    }
  }, 1000);
})();

// CS-15: таңдалған файл атауы (стандартты file өрісінің мәтіні браузер тілінде, сондықтан жасырылған).
document.querySelectorAll("[data-file-input]").forEach(function (input) {
  var form = input.closest("form");
  var label = form && form.querySelector("[data-file-name]");
  if (!label) return;
  input.addEventListener("change", function () {
    if (input.files && input.files.length) label.textContent = input.files[0].name;
  });
});

// QR терезесі: суреттер тек ашылғанда жүктеледі. JavaScript-сіз сілтеме PNG-ді ашады.
(function () {
  const dialog = document.querySelector("[data-qr-dialog]");
  if (!dialog || typeof dialog.showModal !== "function") return;
  const field = (name) => dialog.querySelector('[data-qr-field="' + name + '"]');
  const copy = dialog.querySelector("[data-qr-copy]");
  const copyText = copy.textContent;

  document.querySelectorAll("[data-qr]").forEach((trigger) => {
    trigger.addEventListener("click", (event) => {
      event.preventDefault();
      const data = trigger.dataset;
      field("title").textContent = data.qrTitle;
      field("subtitle").textContent = data.qrSubtitle;
      field("image").src = data.qrImage;
      field("png").href = data.qrPng;
      field("open").href = data.qrOpen;
      field("open").textContent = data.qrOpenLabel;
      // QR ішіндегімен бірдей толық мекенжай.
      field("link").value = new URL(data.qrLink, window.location.origin).href;
      copy.textContent = copyText;
      dialog.showModal();
    });
  });

  copy.addEventListener("click", async () => {
    const input = field("link");
    try {
      await navigator.clipboard.writeText(input.value);
    } catch (error) {
      input.select();
      if (!document.execCommand("copy")) return;
    }
    copy.textContent = copy.dataset.done;
  });
  dialog.querySelector("[data-qr-close]").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
})();
