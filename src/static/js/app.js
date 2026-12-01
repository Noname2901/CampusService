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
