// CampusService жүктеме тесті (k6). Тек тест стендіне қарсы іске қосылады.
// NFR-01: SCENARIO=read  — 30 VU, 5 мин: «Менің өтінімдерім» (студенттер) және кезек (IT мамандары), p95 ≤ 1 с, қате < 1%.
// NFR-02: SCENARIO=write — 30 VU, 5 мин: өтінім құру (POST /requests/new/), p95 ≤ 2 с, техникалық қате < 1%.
// NFR-03: SCENARIO=mixed — 50 VU, 10 мин, 5000 өтінім: оқу p95 ≤ 2 с, жазу p95 ≤ 3 с, қате < 1%.
// Алғашқы 30 с — қыздыру: өлшенетін метрикаларға (read_ms, write_ms, failures) кірмейді.
import http from "k6/http";
import { check, sleep } from "k6";
import { Trend, Rate } from "k6/metrics";

const BASE = __ENV.BASE_URL || "http://localhost:8000";
const SCENARIO = __ENV.SCENARIO || "read";
const PASSWORD = __ENV.LOAD_PASSWORD || "Load-test-Passw0rd";
const ROOM_ID = __ENV.ROOM_ID;
const CATEGORY_ID = __ENV.CATEGORY_ID;
const STUDENTS = parseInt(__ENV.LOAD_STUDENTS || "30", 10);
const WARMUP_MS = 1000 * parseInt(__ENV.WARMUP_S || "30", 10);

const PRESETS = {
  read: { vus: 30, duration: "5m", read: 1000, write: null },
  write: { vus: 30, duration: "5m", read: null, write: 2000 },
  mixed: { vus: 50, duration: "10m", read: 2000, write: 3000 },
};
const preset = PRESETS[SCENARIO];
// Тек сценарийді тексеру үшін (smoke): VUS, DURATION, WARMUP_S. Есепке әдепкі мәндермен іске қосылған нәтижелер ғана кіреді.
if (__ENV.VUS) preset.vus = parseInt(__ENV.VUS, 10);
if (__ENV.DURATION) preset.duration = __ENV.DURATION;
const readMs = new Trend("read_ms", true);
const writeMs = new Trend("write_ms", true);
const failures = new Rate("failures");

const thresholds = { failures: ["rate<0.01"] };
if (preset.read) thresholds.read_ms = [`p(95)<${preset.read}`];
if (preset.write) thresholds.write_ms = [`p(95)<${preset.write}`];

export const options = {
  scenarios: { main: { executor: "constant-vus", vus: preset.vus, duration: preset.duration, gracefulStop: "10s" } },
  thresholds,
  // Сессия VU бойы сақталады (әдепкіде k6 әр итерацияда cookie-ді тазалайды).
  noCookiesReset: true,
  summaryTrendStats: ["avg", "med", "p(90)", "p(95)", "max", "count"],
};

const started = Date.now();
const measured = () => Date.now() - started >= WARMUP_MS;

function csrf(body) {
  const m = body && body.match(/name="csrfmiddlewaretoken" value="([^"]+)"/);
  return m ? m[1] : "";
}

function account() {
  // 1–3-VU: IT мамандары (кезек), қалғаны — студенттер.
  if (SCENARIO !== "write" && __VU % 10 === 0) return { email: `loadit${(__VU / 10) % 3 + 1}@load.test`, role: "it" };
  const n = ((__VU - 1) % STUDENTS) + 1;
  return { email: `loadstudent${String(n).padStart(2, "0")}@load.test`, role: "student" };
}

let me = null;
function login() {
  me = account();
  const page = http.get(`${BASE}/accounts/login/`);
  const res = http.post(`${BASE}/accounts/login/`, { csrfmiddlewaretoken: csrf(page.body), username: me.email, password: PASSWORD },
    { redirects: 0, headers: { Referer: `${BASE}/accounts/login/` } });
  check(res, { "login 302": (r) => r.status === 302 });
}

function read() {
  const url = me.role === "it" ? `${BASE}/requests/queue/` : `${BASE}/requests/my/`;
  const res = http.get(url, { tags: { kind: "read" } });
  // Сессия жоғалса, кіру бетіне бағытталады: мұндай жауап сәтсіз деп саналады.
  const ok = check(res, { "read 200": (r) => r.status === 200 && !r.url.includes("/accounts/login/") });
  if (measured()) { readMs.add(res.timings.duration); failures.add(!ok); }
}

function write() {
  const form = http.get(`${BASE}/requests/new/`);
  const res = http.post(`${BASE}/requests/new/`, {
    csrfmiddlewaretoken: csrf(form.body), building: "C", floor: "1", room: ROOM_ID, workstation: "",
    category: CATEGORY_ID, description: `k6 жүктеме тесті, VU ${__VU}, итерация ${__ITER}`,
  }, { redirects: 0, tags: { kind: "write" }, headers: { Referer: `${BASE}/requests/new/` } });
  const ok = check(res, { "create 302": (r) => r.status === 302 && /^\/requests\/\d+\/$/.test(r.headers.Location || "") });
  if (measured()) { writeMs.add(res.timings.duration); failures.add(!ok); }
}

export default function () {
  if (!me) login();
  if (SCENARIO === "read") read();
  else if (SCENARIO === "write") write();
  else if (me.role === "student" && Math.random() < 0.2) write();
  else read();
  sleep(1);
}
