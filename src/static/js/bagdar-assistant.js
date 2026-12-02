/*
 * «Бағдар» ИИ-көмекшісі (кірген пайдаланушы).
 * - Диалог серверде, сессияда сақталады; беттер арасында панельдің ашық күйі мен
 *   жазылып жатқан мәтін sessionStorage-та (try/catch ішінде) сақталады.
 * - Күйлер: «ойланып жатыр» (сұрау жіберілді), «жауап беріп жатыр» (мәтін біртіндеп шығады),
 *   қате — түсінікті хабар және «Қайталау».
 * - Жауап мәтіні textContent арқылы ғана қойылады (HTML ретінде емес).
 */
(function () {
  "use strict";
  var root = document.querySelector("[data-bagdar-ai]");
  if (!root) return;
  var panel = root.querySelector("#bagdar-panel");
  var dock = root.querySelector("[data-bagdar-dock]");
  // Батырмалар: бүйірлік мәзірдегі/бұрыштағы (dock) және телефондағы жоғарғы панельдегі.
  var openers = [dock].concat(Array.prototype.slice.call(document.querySelectorAll("[data-bagdar-open]")));
  function visibleOpener() {
    for (var i = 0; i < openers.length; i++) if (openers[i].offsetParent !== null) return openers[i];
    return dock;
  }
  var log = root.querySelector("[data-bagdar-log]");
  var status = root.querySelector("[data-bagdar-status]");
  var form = root.querySelector("[data-bagdar-form]");
  var input = form.querySelector("textarea");
  var send = form.querySelector("button[type=submit]");
  var closeBtn = root.querySelector("[data-bagdar-close]");
  var resetBtn = root.querySelector("[data-bagdar-reset]");
  var suggest = root.querySelector("[data-bagdar-suggest]");
  var csrf = form.querySelector("input[name=csrfmiddlewaretoken]").value;
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  var busy = false;
  var lastQuestion = "";

  function store(key, value) {
    try {
      if (value === null) window.sessionStorage.removeItem(key);
      else window.sessionStorage.setItem(key, value);
    } catch (e) { /* жеке режим не сақтау өшірулі — елемейміз */ }
  }
  function read(key) {
    try { return window.sessionStorage.getItem(key); } catch (e) { return null; }
  }

  function scrollDown() {
    log.scrollTop = log.scrollHeight;
  }

  function setOpen(open, focus) {
    panel.hidden = !open;
    openers.forEach(function (b) { b.setAttribute("aria-expanded", open ? "true" : "false"); });
    document.documentElement.classList.toggle("bagdar-open", open);
    root.classList.toggle("is-open", open);
    store("bagdar-open", open ? "1" : null);
    if (open) {
      scrollDown();
      if (focus) input.focus();
    } else if (focus) {
      visibleOpener().focus();
    }
  }

  function setStatus(text, kind) {
    status.textContent = text || "";
    status.className = "bagdar-status" + (kind ? " is-" + kind : "");
  }

  function addMessage(role, text, extra) {
    var item = document.createElement("li");
    item.className = "bagdar-msg bagdar-msg-" + role + (extra && extra.source ? " bagdar-src-" + extra.source : "");
    var p = document.createElement("p");
    p.textContent = text;
    item.appendChild(p);
    log.appendChild(item);
    scrollDown();
    return item;
  }

  function addExtras(item, reply) {
    if (reply.link && reply.link.url) {
      var a = document.createElement("a");
      a.className = "bagdar-link";
      a.href = reply.link.url;
      a.textContent = reply.link.label;
      item.appendChild(a);
    }
    if (reply.note) {
      var note = document.createElement("p");
      note.className = "bagdar-note";
      note.textContent = reply.note;
      item.appendChild(note);
    }
  }

  // «Жауап беріп жатыр»: мәтін біртіндеп шығады (қозғалысты азайту қосулы болса — бірден).
  function typeOut(item, text, done) {
    var p = item.querySelector("p");
    if (reduceMotion.matches || text.length < 2) {
      p.textContent = text;
      done();
      return;
    }
    var i = 0;
    var step = Math.max(2, Math.ceil(text.length / 90));
    (function tick() {
      i = Math.min(text.length, i + step);
      p.textContent = text.slice(0, i);
      scrollDown();
      if (i < text.length) window.setTimeout(tick, 16);
      else done();
    })();
  }

  function ask(question) {
    if (busy) return;
    question = (question || "").trim();
    if (!question) {
      setStatus(root.getAttribute("data-text-empty"), "error");
      input.focus();
      return;
    }
    busy = true;
    lastQuestion = question;
    send.disabled = true;
    addMessage("user", question);
    input.value = "";
    store("bagdar-draft", null);
    var pending = addMessage("bot", "");
    pending.classList.add("is-thinking");
    pending.querySelector("p").innerHTML = '<span class="bagdar-dots" aria-hidden="true"><span></span><span></span><span></span></span>';
    setStatus(root.getAttribute("data-text-thinking"), "thinking");

    var controller = "AbortController" in window ? new AbortController() : null;
    var timer = window.setTimeout(function () { if (controller) controller.abort(); }, 30000);
    fetch(root.getAttribute("data-ask-url"), {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf, "X-Requested-With": "fetch" },
      body: JSON.stringify({ message: question }),
      signal: controller ? controller.signal : undefined
    })
      .then(function (response) {
        return response.json().catch(function () { return {}; }).then(function (data) {
          if (!response.ok) {
            var failure = new Error(data.error || "");
            failure.fromServer = !!data.error; // түсінікті сервер хабары (шектеу, тым ұзын сұрақ)
            throw failure;
          }
          return data.reply;
        });
      })
      .then(function (reply) {
        pending.classList.remove("is-thinking");
        if (reply.source) pending.classList.add("bagdar-src-" + reply.source);
        setStatus(root.getAttribute("data-text-answering"), "answering");
        typeOut(pending, reply.text, function () {
          addExtras(pending, reply);
          setStatus("");
          scrollDown();
        });
      })
      .catch(function (error) {
        pending.classList.remove("is-thinking");
        pending.classList.add("is-error");
        // Желі қатесінде браузердің ағылшынша мәтіні емес, өз түсінікті хабарымыз көрсетіледі.
        var message = error && error.fromServer ? error.message : root.getAttribute("data-text-error");
        pending.querySelector("p").textContent = message;
        var retry = document.createElement("button");
        retry.type = "button";
        retry.className = "bagdar-retry";
        retry.textContent = root.getAttribute("data-text-retry");
        retry.addEventListener("click", function () {
          pending.remove();
          var previous = log.lastElementChild;
          if (previous && previous.classList.contains("bagdar-msg-user")) previous.remove();
          ask(lastQuestion);
        });
        pending.appendChild(retry);
        setStatus(message, "error");
      })
      .then(function () {
        window.clearTimeout(timer);
        busy = false;
        send.disabled = false;
      });
  }

  openers.forEach(function (b) { b.addEventListener("click", function () { setOpen(panel.hidden, true); }); });
  closeBtn.addEventListener("click", function () { setOpen(false, true); });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !panel.hidden) setOpen(false, true);
  });
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    ask(input.value);
  });
  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      ask(input.value);
    }
  });
  input.addEventListener("input", function () { store("bagdar-draft", input.value || null); });
  suggest.addEventListener("click", function (event) {
    var chip = event.target.closest(".bagdar-chip");
    if (chip) ask(chip.textContent);
  });
  resetBtn.addEventListener("click", function () {
    fetch(root.getAttribute("data-reset-url"), {
      method: "POST", credentials: "same-origin", headers: { "X-CSRFToken": csrf, "X-Requested-With": "fetch" }
    }).then(function () {
      Array.prototype.slice.call(log.querySelectorAll(".bagdar-msg:not(.bagdar-msg-intro)")).forEach(function (n) { n.remove(); });
      setStatus("");
      input.focus();
    });
  });

  // Беттер арасында: ашық панель мен жоба мәтінді қалпына келтіру (фокусты ұрламай).
  var draft = read("bagdar-draft");
  if (draft) input.value = draft;
  // Телефонда панель бетті жаппауы үшін өтуден кейін жабық қалады (диалог сақталған, батырма ашады).
  if (read("bagdar-open") === "1" && window.matchMedia("(min-width: 768px)").matches) setOpen(true, false);
})();
