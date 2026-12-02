// «Бағдар» кеңесі: батырма облачконы ашады/жабады. Esc және сырттан басу жабады, фокус батырмаға оралады.
(function () {
  "use strict";
  var root = document.querySelector("[data-bagdar]");
  if (!root) return;
  var toggle = root.querySelector("[data-bagdar-toggle]");
  var bubble = root.querySelector("#bagdar-bubble");
  var close = root.querySelector("[data-bagdar-close]");

  function setOpen(open, returnFocus) {
    bubble.hidden = !open;
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    root.classList.toggle("is-open", open);
    if (open) close.focus();
    else if (returnFocus) toggle.focus();
  }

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
    if (!bubble.hidden && !root.contains(event.target)) setOpen(false, false);
  });
})();
