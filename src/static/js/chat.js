// Ортақ чат: соңғы хабарламаға айналдыру және жаңа хабарламаларды мерзімді жүктеу.
// JavaScript жұмыс істемесе де, чат толық жұмыс істейді (форма + бетті жаңарту).
(function () {
  var log = document.querySelector("[data-chat-log]");
  if (!log) return;
  var form = document.querySelector("[data-chat-form]");

  function lastId() {
    var items = log.querySelectorAll("[data-id]");
    return items.length ? items[items.length - 1].getAttribute("data-id") : "";
  }
  function nearBottom() {
    return log.scrollHeight - log.scrollTop - log.clientHeight < 80;
  }
  function toBottom() {
    log.scrollTop = log.scrollHeight;
  }
  toBottom();

  // Ctrl/Cmd + Enter — жіберу (Enter жаңа жолға қалады, телефонда да ыңғайлы).
  if (form) {
    var area = form.querySelector("textarea");
    if (area) {
      area.addEventListener("keydown", function (event) {
        if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
          event.preventDefault();
          form.requestSubmit ? form.requestSubmit() : form.submit();
        }
      });
    }
  }

  function refresh() {
    if (document.hidden) return;
    // Шағым формасы ашық болса немесе фокус журнал ішінде болса, мазмұнды ауыстырмаймыз.
    if (log.querySelector("details[open]") || log.contains(document.activeElement) && document.activeElement !== log) return;
    fetch(log.getAttribute("data-chat-url"), { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } })
      .then(function (response) { return response.ok ? response.text() : null; })
      .then(function (html) {
        if (html === null) return;
        var box = document.createElement("div");
        box.innerHTML = html;
        var items = box.querySelectorAll("[data-id]");
        var newest = items.length ? items[items.length - 1].getAttribute("data-id") : "";
        if (newest === lastId()) return;
        var stick = nearBottom();
        log.innerHTML = html;
        if (stick) toBottom();
      })
      .catch(function () {});
  }
  setInterval(refresh, 10000);
})();
