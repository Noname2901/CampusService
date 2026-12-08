# Портфолио: ЛЗ 1–15

Күйі: 05.12.2026, `main` `c49bd40`; 07.12.2026-да Word есептерімен салыстырылып жаңартылды (`main` `80a1fe9`). Курстың 15 позициясы бойынша тексеру және «5 минутта» маршруты: [docs/portfolio/README.md](../portfolio/README.md), [README](../../README.md#5-минутта-не-көрсету-керек). «Талап» курстың ресми тақырыптық жоспары бойынша жазылған. ЛЗ5–9 және ЛЗ12 үшін репозиторийдегі чек-листтер мен жоспар да қолданылды: [lz8_rc1_checklist.md](../rc1/lz8_rc1_checklist.md), [lz9_checklist.md](../sprints/lz9_checklist.md), [bagdar-lz12-plan.md](../ai/bagdar-lz12-plan.md). Курс методичкасы, эталондар мен басқалардың есептері репозиторийге енгізілмейді.

Әр ЛЗ төрт тармақпен сипатталады: **Істелгені** → **Көрсету** (қорғауда не ашу керек) → **Дәлел** (файл, PR, CI) → **Қалғаны**. «Дәлел» тармағына тек тексерілген сілтемелер жазылды: файлдар `main`-да бар, PR, Issue және CI GitHub-та бар. Дәлел жоқ болса, ол «Қалғаны» тармағында көрсетілген.

Қорғауға арналған қысқа памятка (kk): [defence-notes.md](defence-notes.md).

**Word есептерін тексеру (07.12.2026, `main` `80a1fe9`):** [reports-verification.md](reports-verification.md). Онда әр ЛЗ бойынша автордың Word есебі методичканың чек-листімен және осы репозиториймен салыстырылған: не расталды, қайда ашу керек, не жетіспейді. Нұрлыбектің міндеттері беттің соңында.

**Кім не істеді (08.12.2026):** [team-contributions.md](team-contributions.md) — ЛЗ бойынша әр қатысушының үлесі және дәлелі. Нұрлыбектің бағанын ол өз GitHub аккаунтынан толтырды ([PR #78](https://github.com/Noname2901/CampusService/pull/78)).

**Әр ЛЗ-ның жеке беті (08.12.2026):** `lz01/` … `lz15/` — қысқа теория, не жасалды, скриншоттар мен графиктер, кім не істеді, қорғаудағы сұрақтар. Беттерді жүктегендер: ЛЗ 3, 4, 6, 8, 9, 11, 14 — Нұрлыбек ([PR #79](https://github.com/Noname2901/CampusService/pull/79)); ЛЗ 1, 2, 5, 7, 10, 12, 13, 15 — Нурсейит ([PR #80](https://github.com/Noname2901/CampusService/pull/80)). Сілтемелер — төмендегі кестенің «Бет» бағанында.

**Методичканың папкалары мен осы репозиторийдің сәйкестігі.** Методичка `docs/qa/` және `docs/ops/` папкаларын күтеді. Осы жобада олардың мазмұны басқа жерде тұр:

| Методичка | Осы репозиторий | Мазмұны |
| --- | --- | --- |
| `docs/qa/` | [docs/testing/](../testing/test-plan.md) | Тест жоспары, UAT, postmortem, runbook (ЛЗ11) |
| `docs/ops/` | [docs/release/](../release/release-plan.md) | Релиз жоспары, rollback (ЛЗ10) |
| Wiki «Журнал сдач» | осы бет | Wiki жеке репозиторийде өшірулі (`has_wiki: false`) |

## Жылдам навигация

| ЛЗ | Бет | Тақырып | Күйі |
| --- | --- | --- | --- |
| [1](#лз-1) | [lz01](lz01/README.md) | Вакансиялар, құзыреттер, сәтсіз жоба, команда карточкасы | Word-тан көшірілді; шешім қабылдайтын адам аталмаған |
| [2](#лз-2) | [lz02](lz02/README.md) | Жеткізу моделі, ADR, GitHub Projects | Орындалды, Projects скриншоты жоқ |
| [3](#лз-3) | [lz03](lz03/README.md) | Бизнес-кейс, жарғы, TCO/ROI | Орындалды; демеуші аталмаған, baseline өлшенбеген |
| [4](#лз-4) | [lz04](lz04/README.md) | Сұхбаттар, story map, backlog, NFR | Орындалды, сұхбат дәлелі жоқ |
| [5](#лз-5) | [lz05](lz05/README.md) | WBS, релиз жоспары, тәуелділіктер, RACI | Орындалды |
| [6](#лз-6) | [lz06](lz06/README.md) | Monte Carlo болжамы | Орындалды |
| [7](#лз-7) | [lz07](lz07/README.md) | RAID, STRIDE, compliance, Trivy, Gitleaks | Ішінара: EMV жоқ, сканерлеу Django кодына дейін жасалған |
| [8](#лз-8) | [lz08](lz08/README.md) | SoW, SLA/SLO, бюджет | Орындалды |
| [9](#лз-9) | [lz09](lz09/README.md) | Kanban, спринттер, ағын метрикалары | Ішінара |
| [10](#лз-10) | [lz10](lz10/README.md) | CI/CD, DORA, релиз және rollback | Орындалды, CFR/MTTR — N/D |
| [11](#лз-11) | [lz11](lz11/README.md) | Тестілеу жоспары, UAT, runbook, postmortem | Құжаттар дайын, басқа команданың UAT-і өткізілмеді |
| [12](#лз-12) | [lz12](lz12/README.md) | «Бағдар»: ИИ функциясы, eval, құн, ADR | Замер жүргізілді, тәуелсіз адам белгілеуі жоқ |
| [13](#лз-13) | [lz13](lz13/README.md) | PM статус-есебін автоматтандыру | Автоматтандыру жұмыс істейді; уақыт үнемі өлшенбеген |
| [14](#лз-14) | [lz14](lz14/README.md) | WSJF, дашборд, статус-есеп, енгізу жоспары | Орындалды; бюджет фактісі жоқ, рөлдік ойын — сценарий |
| [15](#лз-15) | [lz15](lz15/README.md) | Қорғау, жоспар → факт, сабақтар, сұхбат, түйіндеме | [ЛЗ15 есебі](../portfolio/lz15-report.md) дайын; ретроспектива, репетиция, симуляция өткізілмеген |

Барлық ЛЗ-ға ортақ өнім дәлелі — бет соңында, «Өнім және шығарылым» бөлімінде.

## ЛЗ 1

- **Талап:** 10 вакансияны талдау, құзыреттер картасы, сәтсіз IT жобаны талдау, командалық жоба карточкасы.
- **Істелгені:** 10 вакансия (02.09.2026), жиілік кестесі, 20 жолдық құзыреттер картасы, апталар мен ЛЗ бойынша даму жоспары, TSB кейсі (FCA), жоба карточкасы. Мазмұн 07.12.2026-да автордың Word есебінен көшірілді.
- **Көрсету:** [lz01-market-analysis.md](lz01-market-analysis.md), [README](../../README.md), [product-plan.md](../product-plan.md), Issue [#1](https://github.com/Noname2901/CampusService/issues/1) (жоба шекарасы, жабық).
- **Дәлел:** жиілік кестесі скриптпен тексерілді ([reports-verification.md](reports-verification.md#лз-1--еңбек-нарығы-құзыреттер-tsb-кейсі)).
- **Қалғаны:**
  - карточкада шешім қабылдайтын нақты адам аталмаған;
  - вакансия беттері 07.12-де қайта ашылмады, олардың көшірмелері сақталмаған.

## ЛЗ 2

- **Талап:** жеткізу моделін таңдау, ADR, GitHub Projects жұмыс кеңістігі.
- **Істелгені:** жеткізу моделі таңдалып, ADR-мен бекітілді; Issue үлгілері; репозиторий құрылымы.
- **Көрсету:** [ADR-001 жеткізу моделі](../adr/0001-model-postavki.md), [жеткізу модельдерін салыстыру](../../delivery-model-case-comparison.md), [Issue үлгілері](../../.github/ISSUE_TEMPLATE), [lz2-traceability.md](../requirements/lz2-traceability.md) (ЛЗ2 тапсырмалары → Issue).
- **Дәлел:** Issue [#2](https://github.com/Noname2901/CampusService/issues/2) (жабық); PR [#16](https://github.com/Noname2901/CampusService/pull/16), [#17](https://github.com/Noname2901/CampusService/pull/17), [#18](https://github.com/Noname2901/CampusService/pull/18), [#19](https://github.com/Noname2901/CampusService/pull/19), [#20](https://github.com/Noname2901/CampusService/pull/20).
- **Қалғаны:**
  - GitHub Projects тақтасының сілтемесі [requirements/README.md](../requirements/README.md)-де бар, бірақ қолжетімділігі расталмады; тақтаның скриншоты жоқ;
  - коммиттер тек иесінен және ИИ құралынан, басқа қатысушылардың коммиті жоқ;
  - Wiki өшірулі.

## ЛЗ 3

- **Талап:** бизнес-кейс, жоба жарғысы, TCO/ROI қаржылық моделі.
- **Істелгені:**
  - бизнес-кейс: 4 балама, 3 жылдық TCO, ROI, NPV, өтелу, Cost of Delay, сезімталдық, break-even;
  - жоба жарғысы, демеушіге 5 минуттық қорғау жоспары;
  - қаржылық модель; кейін (ЛЗ8) 12 айлық бюджет пен 3 жылдық TCO.
- **Көрсету:** [lz03-business-case.md](lz03-business-case.md), [docs/finmodel.ods](../finmodel.ods), [CampusService_budget.xlsx](../finmodel/CampusService_budget.xlsx), [budget_and_unit_economics.md](../finmodel/budget_and_unit_economics.md).
- **Дәлел:** PR [#21](https://github.com/Noname2901/CampusService/pull/21); сандар 07.12.2026-да қайта есептелді ([reports-verification.md](reports-verification.md#лз-3--бизнес-кейс-жарғы-қаржылық-модель)).
- **Қалғаны:**
  - демеуші аты-жөнімен аталмаған;
  - baseline (12 мин, 20 өтінім/апта) өлшенбеген, 30.11.2026 мерзімі өтті.

## ЛЗ 4

- **Талап:** сұхбаттар, story map, backlog, функционалдық емес талаптар.
- **Істелгені:** стейкхолдерлер, story map, backlog (CS-01…CS-15) GWT критерийлерімен, NFR, мәртебелер ағыны.
- **Көрсету:** [requirements/README.md](../requirements/README.md), [story map](../requirements/story-map.png), [backlog.md](../requirements/backlog.md), [issues/](../requirements/issues/), [nfr.md](../requirements/nfr.md), [invest.md](../requirements/invest.md), [workflow.md](../requirements/workflow.md), [stakeholders.md](../requirements/stakeholders.md), [communications.md](../requirements/communications.md), [sources.md](../requirements/sources.md).
- **Дәлел:** PR [#22](https://github.com/Noname2901/CampusService/pull/22), [#31](https://github.com/Noname2901/CampusService/pull/31); Issue [#4](https://github.com/Noname2901/CampusService/issues/4)–[#14](https://github.com/Noname2901/CampusService/issues/14), [#23](https://github.com/Noname2901/CampusService/issues/23)–[#30](https://github.com/Noname2901/CampusService/issues/30).
- **Қалғаны:** [interviews.md](../requirements/interviews.md) — екі сұхбат өткізілгені расталмаған, жауаптар мен дәйексөздер жоқ.

## ЛЗ 5

- **Талап:** WBS, релиз жоспары, тәуелділіктер, RACI.
- **Істелгені / Көрсету:** [wbs.md](../plan/wbs.md), [wbs-dictionary.md](../plan/wbs-dictionary.md), [increments.md](../plan/increments.md), [dependencies.md](../plan/dependencies.md), [team-raci.md](../plan/team-raci.md), [capacity.md](../plan/capacity.md).
- **Дәлел:** PR [#32](https://github.com/Noname2901/CampusService/pull/32).
- **Қалғаны:** —

## ЛЗ 6

- **Талап:** ықтимал мерзім бағасы / Monte Carlo.
- **Істелгені / Көрсету:** [notebook](../../notebooks/CampusService_LZ6.ipynb), [results/](../../results/) (гистограмма, CDF, болжам), [slides](../../slides/CampusService_LZ6_forecast.pptx), [data/](../../data/), [README_LZ6.txt](../../README_LZ6.txt).
- **Дәлел:** PR [#33](https://github.com/Noname2901/CampusService/pull/33); 07.12.2026 notebook басынан іске қосылып, `results/` файлдары байт бойынша қайталанды. Colab-қа тәуелділік осы PR-да алынды.
- **Қалғаны:** planning poker өрістері бос (командалық бағалау өткізілмеген).

## ЛЗ 7

- **Талап:** RAID-log, STRIDE, compliance checklist, Trivy және Gitleaks.
- **Істелгені / Көрсету:** [threat_model_stride.md](../security/threat_model_stride.md), [raid_log.md](../security/raid_log.md), [compliance_checklist.md](../security/compliance_checklist.md), [scan_results.md](../security/scan_results.md), [gitleaks-report.json](../security/gitleaks-report.json).
- **Дәлел:** коммит [6b607d7](https://github.com/Noname2901/CampusService/commit/6b607d7).
- **Қалғаны:**
  - [raid_log.md](../security/raid_log.md) I-01 («ЛЗ7 артефакттары әлі қосылмаған») ескірген;
  - резерв EMV арқылы есептелмеген;
  - SEC-01…03 GitHub Issue ретінде ашылмаған;
  - STRIDE шараларының мәртебесі жоқ;
  - Trivy/Gitleaks 28.10-да, Django кодына дейін іске қосылған — қайталау керек;
  - compliance тексеру парағында «ИИ жоқ» деп тұр, бұл ескірген.

## ЛЗ 8

- **Талап:** SoW, SLA/SLO, бюджет және юнит-экономика.
- **Істелгені / Көрсету:** [sow.md](../contracts/sow.md), [sla_slo.md](../sla/sla_slo.md), [CampusService_budget.xlsx](../finmodel/CampusService_budget.xlsx), [budget_and_unit_economics.md](../finmodel/budget_and_unit_economics.md).
- **Дәлел:** коммит [30ea4a9](https://github.com/Noname2901/CampusService/commit/30ea4a9).
- **Қалғаны:** —

## ЛЗ 9

- **Талап:** Kanban тақтасы, WIP, DoR/DoD, екі спринт, ағын метрикалары, CFD, ретроспектива.
- **Істелгені / Көрсету:** [sprint_plan.md](../sprints/sprint_plan.md), [workflow.md](../sprints/workflow.md), [retrospective.md](../sprints/retrospective.md), [github_projects_export.tsv](../sprints/github_projects_export.tsv), [flow_metrics.csv](../sprints/flow_metrics.csv).
- **Дәлел:** коммиттер [9042cfe](https://github.com/Noname2901/CampusService/commit/9042cfe), [16b16f6](https://github.com/Noname2901/CampusService/commit/16b16f6).
- **Қалғаны:**
  - [lz9_checklist.md](../sprints/lz9_checklist.md)-де бірде-бір тармақ белгіленбеген;
  - `flow_metrics.csv`-те күндер мен cycle time бос (16 жолдың 0-інде);
  - CFD мен скриншоттар жоқ;
  - Word/Excel-дегі күндер — симуляция (GitHub-та #4–#14 бір күнде, 28.10.2026 жабылған); Sprint 2 циклі 3,2 күн, есептегі 2,8 емес ([тексеру](reports-verification.md#лз-9--екі-спринт)).

## ЛЗ 10

- **Талап:** CI/CD, нақты деректер бойынша төрт DORA метрикасы, релиз және кері қайтару (rollback) жоспары.
- **Істелгені:**
  - DORA метрикалары Render Events бойынша есептелді: deployment frequency 5,5/күн (11 бірегей SHA, 2 күн), lead time медианасы 3,5 мин (merge → бірінші Live);
  - CI/CD талаптарымен салыстырылды.
- **Көрсету:** [DORA дашборды](../dora/dashboard.md), [docs/dora/README.md](../dora/README.md), [скрипт](../../scripts/dora_metrics.py) (`python3 scripts/dora_metrics.py --check`), [Render Events скриншоттары](../dora/screenshots/), [релиз жоспары](../release/release-plan.md), [кері қайтару чек-листі](../release/rollback-checklist.md), [ci.yml](../../.github/workflows/ci.yml).
- **Дәлел:** PR [#49](https://github.com/Noname2901/CampusService/pull/49); `main` CI run [47173603098](https://github.com/Noname2901/CampusService/actions/runs/47173603098).
- **Қалғаны:**
  - CFR мен MTTR — N/D: инциденттер тіркелмеген, журнал енді ғана енгізілді;
  - CI-да линтер, тәуелділіктерді сканерлеу және артефакт жариялау жоқ;
  - `main` қорғалмаған: API `403 Upgrade to GitHub Pro or make this repository public`; «қызыл CI merge-ті бұғаттайды» талабы орындалмайды;
  - екі жақсарту 17.12.2026-да қайта есептеледі.

## ЛЗ 11

- **Талап:** тестілеу жоспары, кемінде 8 UAT сценарийі, басқа командамен қабылдау, postmortem, runbook.
- **Істелгені:**
  - тестілеу жоспары;
  - күтілетін нәтижелері бар 11 UAT сценарийі;
  - қабылдау хаттамасының үлгісі;
  - runbook, postmortem үлгісі;
  - тест стендіндегі жүктеме тесті.
- **Көрсету:** [Тестілеу жоспары](../testing/test-plan.md), [11 UAT сценарийі](../testing/uat-scenarios.md), [қабылдау хаттамасының үлгісі](../testing/acceptance-protocol-template.md), [runbook](../testing/runbook.md), [postmortem үлгісі](../testing/postmortem-template.md), [жүктеме тестінің есебі](../testing/load/load-test-report.md).
- **Дәлел:**
  - жүктеме: NFR-02 өтті; NFR-01, NFR-03 өтпеді, ықтимал себебі — дерекқордың 0,1 CPU шегі;
  - қолмен тексеру: [protocol-7.1.md](../release/protocol-7.1.md) (NUR-2026-00005 — UAT-01, 03, 04, 05, иесінің растауы);
  - PR [#50](https://github.com/Noname2901/CampusService/pull/50); `main` CI run [47184987694](https://github.com/Noname2901/CampusService/actions/runs/47184987694).
- **Қалғаны:**
  - басқа команданың UAT-і **өткізілмеді** (хаттама толтырылмаған);
  - UAT-02, 06–11 тек тест стендінде AI өткізді, 06.12.2026, барлығы «Өтті» ([есеп](../testing/uat-run-2026-12-06-stand.md)); production-да және адам қолмен өткізілмеді;
  - NFR-01 және NFR-03 шектен асты; production-да жүктеме өлшенбеді;
  - postmortem тек үлгі, толтырылған postmortem жоқ;
  - автордың ЛЗ11 Word есебі басқа жоба (QuestPlanner) туралы, оны осы материалдармен ауыстыру керек.

## ЛЗ 12

- **Талап:** «Бағдар»: бір өлшенетін ИИ функциясы — карточка, eval-жиынтық, метрикалар, құн, тәуекелдер, ADR.
- **Істелгені (05.12.2026, нақты прогон):**
  - функция карточкасы, тәуекелдер карточкасы, құн есебі;
  - ADR-0002 (ұсынылған: әзірге енгізбейміз);
  - иесінің ескі GitHub прогоны (ереже, TF-IDF) архивпен бірдей болып қайта өндірілді, шектеулері жазылды;
  - жаңа kk/ru/en жиынында (36 мысал, 6 күрделі) ережелер, TF-IDF және Qwen2.5 3B/7B (Ollama, zero-shot, few-shot, few-shot + бас тарту) салыстырылды.
- **Көрсету:** [ЛЗ-12 есебі](../ai/bagdar-lz12-report.md) → [evals/results.md](../../evals/results.md) (қалай іске қосу және қалай оқу) → [metrics.md](../../evals/results/2026-12-05/metrics.md) (кестелер, confusion matrix, қателер) → [cost.md](../../evals/results/2026-12-05/cost.md) → [ADR-0002](../adr/0002-bagdar-category-suggestion.md) → [ескі GitHub прогоны](../../evals/legacy_github/README.md).
- **Дәлел:**
  - [dataset.jsonl](../../evals/dataset.jsonl), [train.jsonl](../../evals/train.jsonl), [rules.py](../../evals/rules.py), [prompts/](../../evals/prompts/README.md), [run.py](../../evals/run.py);
  - өңделмеген жауаптар [evals/raw/](../../evals/raw/);
  - CI тесті [tests/test_bagdar_eval.py](../../tests/test_bagdar_eval.py) — жиын, утечка, метрикалар, сақталған нәтижелердің сәйкестігі;
  - осы PR.
- **Нәтиже қысқаша:**
  - Qwen2.5-7B few-shot: accuracy 97,2%, macro-F1 0,98; ережелер v1: 0,96; ескі 24 ереже жаңа жиында: 0,65;
  - қабылдау критерийі **расталмады** (`computer` санатында ережелерден төмен);
  - бас тарту ережесі бір рет те іске қосылмады;
  - құны: API $0,13/ай, өз серверде кемінде $85/ай, бұрылу нүктесі ≈ 0,64–2,2 млн сұрау/ай.
- **Қалғаны:**
  - жаңа жиынның мәтіндері мен эталонын Claude Code жазды — **тәуелсіз адам белгілеуі жоқ** (`labels_a.csv`, `labels_b.csv` бос);
  - бизнес-метриканы өлшеу үшін сайтта санатты түзету әрекеті жоқ (Change Request керек);
  - функция сайтқа енгізілмеген (ADR бойынша).

## ЛЗ 13

- **Талап:** PM процесін автоматтандыру (Python + GitHub API + Ollama + Actions cron), екі өткен спринт бойынша есеп, сплошной тексеру және неточностар журналы, кемінде үш қолмен замер бойынша таза үнем, командаға нұсқаулық.
- **Істелгені (05.12.2026):**
  - `pm/status_report.py`: GitHub API суреті → фактілер (сандарды скрипт есептейді) → жергілікті Qwen2.5 черновигі → Markdown есеп сілтемелерімен;
  - Sprint 1 (14–20.10) және Sprint 2 (21–27.10) есептері, плюс соңғы апта (29.11–05.12);
  - 12 черновик (3B/7B × промпт v1/v2 × 3 кезең) толық тексерілді — 58 жазбалы журнал;
  - иесінің архиві (`sprint.py`, `check_reports.py`) байт-байтқа қайталанды, Word-есеппен және GitHub-пен салыстырылды;
  - апталық workflow (тегін runner, модельсіз), хронометраж хаттамасы, `savings.py`.
- **Көрсету:** [ЛЗ13 есебі](../pm/lz13-report.md) → [Sprint 1](../../pm/reports/2026-12-05/status_sprint-1.md), [Sprint 2](../../pm/reports/2026-12-05/status_sprint-2.md) → [тексеру журналы](../../pm/reports/2026-12-05/inaccuracy_log.md) → [нұсқаулық және тыйым салынған деректер](../../pm/README.md) → [хронометраж хаттамасы](../../pm/timing_protocol.md).
- **Дәлел:** [status_report.py](../../pm/status_report.py), [verify.py](../../pm/verify.py), [промпттар](../../pm/prompts/), [шикі жауаптар](../../pm/reports/2026-12-05/raw7b/), [pm-status.yml](../../.github/workflows/pm-status.yml), тест [test_pm_status.py](../../tests/test_pm_status.py); осы PR.
- **Нәтиже қысқаша:**
  - ЛЗ9 спринттерінің GitHub-та ізі жоқ: #4–#14 28.10.2026 жабылған, PR мен коммит жоқ;
  - ЛЗ9 кестесінде қате: Sprint 2 циклі 3,2 (2,8 емес), WIP CFD-ге қайшы;
  - модель черновиктерінің мағыналық қате үлесі 11–52%, түзетусіз жарамды черновик 0/12;
  - ұсыныс — модельсіз фактілер кестесі.
- **Қалғаны:**
  - уақыт үнемі **«не измерена»**: қолмен дайындаудың үш замері жоқ ([хаттама](../../pm/timing_protocol.md)), әзірлеу уақытын иесі толтырады;
  - журналды жоба иесі әлі қарамаған;
  - ЛЗ9 материалдарының қайшылығы (кесте мен `flow_metrics.csv`) түзетілмеген.

## ЛЗ 14

- **Талап:** 10 бастаманың WSJF кестесі, нақты деректерден дашборд (6 панель, адресаттары бөлек), бір беттік статус-есеп «шешім керек» бөлімімен, 4 апталық кешігу бойынша үш нұсқа, өзгерістерді енгізу жоспары.
- **Істелгені (05.12.2026):**
  - WSJF: иесінің 02.12 бағалары 05.12-дегі GitHub күйімен жаңартылды, әр өзгерістің себебі көрсетілген; WIP лимиті — 2;
  - дашборд `pm/dashboard.py` GitHub API суретінен және сілтемелері бар файлдардан жасалады;
  - статус-есеп (сары, шешім 10.12.2026 дейін, әдепкі нұсқасымен);
  - A/B/C нұсқалары ЛЗ3 кешігу құнымен, ұсыныс — B;
  - пилот бойынша өзгерістер жоспары: параллель жұмыс және әр қадамның сәттілік белгісі;
  - Word-есеппен 13 тармақ бойынша салыстыру.
- **Көрсету:** [ЛЗ14 есебі](../pm/lz14-report.md) → [WSJF](../pm/wsjf.md) → [дашборд](../pm/dashboard.md) → [статус-есеп](../pm/lz14-status-report.md).
- **Дәлел:** [wsjf.py](../../pm/wsjf.py), [dashboard.py](../../pm/dashboard.py), [initiatives.json](../../pm/portfolio/initiatives.json), [dashboard_inputs.json](../../pm/portfolio/dashboard_inputs.json), [GitHub суреті](../../pm/dashboard/2026-12-05/github.json), тест [test_pm_status.py](../../tests/test_pm_status.py); осы PR.
- **Қалғаны:**
  - бюджет фактісі — дерек жоқ (төлем тізілімі берілмеген);
  - WSJF бағалары мен кешігу сценарийі — допущение;
  - демеушімен рөлдік ойын басқа командамен өткізілмеген, жауаптар дайындалған сценарий ретінде берілген;
  - пилот өткізілмеген.

## ЛЗ 15

- **Талап:** 15 минуттық қорғау (тірі демо, бизнес-кейс, жоспар → факт, ағын және DORA, тәуекелдер, бюджет, ИИ шешімі, сабақтар), бір репозиторийдегі портфолио, финалдық ретроспектива және алынған сабақтар, сұхбат симуляциясы, түйіндеме және профиль.
- **Істелгені (05.12.2026):**
  - уақыт бөлінісі бар сөз мәтіні, 4 минуттық демо сценарийі (терезелер реті, қадамдар, уақыт шектері), үш запас нұсқа: жергілікті іске қосу, видео жазу жоспары, скриншоттар;
  - 9 слайд, спикер жазбаларымен (қайта жасалатын `deck/build.js`);
  - 23 жолдық жоспар → факт кестесі дереккөздерімен; бизнес-кейс (ЛЗ3 және ЛЗ8 модельдерінің қайшылығы көрсетілген), тәуекелдер, «Бағдар» шешімі;
  - курстың 15 позициясы бойынша портфолио тексеруі, README-дегі «5 минутта» маршруты;
  - 12 сабақтан тұратын черновик (не болды → не түсіндік → не өзгертеміз) және ретроспективада расталатын тармақтар;
  - 07.12.2026: жинақ есеп [lz15-report.md](../portfolio/lz15-report.md) — 11 бөлім, менің нақты үлесім мен ИИ-ді пайдалану, 07.12 сандары;
  - сұхбат жиынтығы: 90 секундтық әңгіме (07.12-де ИИ рөлі мен тест саны түзетілді), төрт міндетті сұраққа жауап, мини-кейс, рубрика, бес сұрақ, түйіндеме черновигі және профиль мәтіні.
- **Көрсету:** [ЛЗ15 есебі](../portfolio/lz15-report.md) → [портфолио тексеруі](../portfolio/README.md) → [қорғау](../portfolio/defence.md) және [слайдтар](../portfolio/CampusService_LZ15_defence.pptx) → [жоспар → факт](../portfolio/plan-vs-fact.md) → [сабақтар](../portfolio/lessons-learned.md) → [сұхбат жиынтығы](../portfolio/interview-kit.md).
- **Дәлел:** осы PR; сандардың бәрі сілтеме берілген артефакттардан және GitHub API-ден (05.12.2026).
- **Қалғаны:**
  - финалдық ретроспектива **өткізілмеді** — сабақтар черновик күйінде;
  - демо репетициясы, видео және сұхбат симуляциясы өткізілмеді (рубрика хаттамасы бос);
  - репозиторий жеке — оқытушының қолжетімділігі оның аккаунтынан тексерілмеген;
  - еңбек, бюджет, CFR, MTTR және бизнес-метриканың фактісі — N/D.

## Өнім және шығарылым (барлық ЛЗ үшін ортақ дәлел)

| Не | Дәлел |
| --- | --- |
| Жұмыс істейтін сайт | https://campusservice.onrender.com |
| Архитектура | [docs/architecture.md](../architecture.md) — GitHub Actions → Render Blueprint → Django, PostgreSQL, Cloudflare R2 (көшірмелер, аватарлар, өтінім фотолары), SMTP |
| Техникалық витрина | [docs/release/evidence.md](../release/evidence.md) — CI, `/health/`, Render Events, production-дағы өтінім фотосы (№7), Render-дегі `restore_check` (06.12.2026); жетіспейтін скриншоттардың тізімі |
| Қалпына келтіру | Render, 06.12.2026: `restore_check: ok`, 32 кесте, 584 жол, айырмашылық жоқ, 3,04 с ([ADR-0003](../adr/0003-render-hosting.md), PR [#67](https://github.com/Noname2901/CampusService/pull/67) біріктірілген); CI-да әр PR-да `restore_drill.sh` |
| Шығарылым хаттамасы (7.1) | [docs/release/protocol-7.1.md](../release/protocol-7.1.md) — NUR-2026-00005 «Жабылды» (жоба иесінің растауы) |
| CI | [ci.yml](../../.github/workflows/ci.yml); соңғы `main`: [Actions run 47664839889](https://github.com/Noname2901/CampusService/actions/runs/47664839889) (`ca9695a`, 06.12.2026) — екі job те сәтті, 497 тест |
| Әзірлеу кезеңдері (PR) | [#34](https://github.com/Noname2901/CampusService/pull/34) құжаттама, [#35](https://github.com/Noname2901/CampusService/pull/35)–[#37](https://github.com/Noname2901/CampusService/pull/37) 1–3-кезеңдер, [#38](https://github.com/Noname2901/CampusService/pull/38) Render, [#39](https://github.com/Noname2901/CampusService/pull/39) UI, [#40](https://github.com/Noname2901/CampusService/pull/40) QR, [#41](https://github.com/Noname2901/CampusService/pull/41) дедлайн/email, [#42](https://github.com/Noname2901/CampusService/pull/42) қауымдастық, [#43](https://github.com/Noname2901/CampusService/pull/43) басты бет, [#44](https://github.com/Noname2901/CampusService/pull/44) профиль, [#45](https://github.com/Noname2901/CampusService/pull/45) «Бағдар», [#46](https://github.com/Noname2901/CampusService/pull/46) аккаунттар, [#47](https://github.com/Noname2901/CampusService/pull/47) релизді тексеру, [#48](https://github.com/Noname2901/CampusService/pull/48) портфолио |
| Шешімдер | [ADR-001](../adr/0001-model-postavki.md), [ADR-0002](../adr/0002-bagdar-category-suggestion.md), [ADR-0003](../adr/0003-render-hosting.md), [ADR-0004](../adr/0004-email-outbox.md), [ADR-0005](../adr/0005-bagdar-assistant.md), [CR-01](../contracts/cr-01-bagdar-assistant.md) |
