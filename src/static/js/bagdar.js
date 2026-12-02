// «Бағдар» кеңесі: батырма облачконы ашады/жабады. Esc және сырттан басу жабады, фокус батырмаға оралады.
// Телефонда (≤ 600 px) облачко бет ағынында, «Кіру» / «Тіркелу» / «Кабинетке өту» батырмаларының
// астында ашылады — олар әрқашан көрінеді және басылады. Үлкен экранда — бұрыштағы қалқымалы облачко.
(function () {
  "use strict";
  var root = document.querySelector("[data-bagdar]");
  if (!root) return;
  var toggle = root.querySelector("[data-bagdar-toggle]");
  var bubble = root.querySelector("#bagdar-bubble");
  var close = root.querySelector("[data-bagdar-close]");
  var slot = document.querySelector("[data-bagdar-slot]");
  var compact = window.matchMedia("(max-width: 600px)");

  function place() {
    var inline = compact.matches && !!slot;
    if (inline && bubble.parentNode !== slot) slot.appendChild(bubble);
    if (!inline && bubble.parentNode !== root) root.insertBefore(bubble, toggle);
    bubble.classList.toggle("bagdar-bubble-inline", inline);
  }

  function setOpen(open, returnFocus) {
    bubble.hidden = !open;
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    root.classList.toggle("is-open", open);
    if (open) {
      close.focus({ preventScroll: true });
      if (bubble.classList.contains("bagdar-bubble-inline")) {
        bubble.scrollIntoView({ block: "nearest", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      }
    } else if (returnFocus) {
      toggle.focus();
    }
  }

  place();
  if (compact.addEventListener) compact.addEventListener("change", place);

  toggle.addEventListener("click", function () {
    setOpen(bubble.hidden, true);
  });
  close.addEventListener("click", function () {
    setOpen(false, true);
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !bubble.hidden) setOpen(false, true);
  });
  document.addEventListener("click", function (event) {
    if (bubble.hidden || bubble.contains(event.target) || toggle.contains(event.target)) return;
    setOpen(false, false);
  });
})();
