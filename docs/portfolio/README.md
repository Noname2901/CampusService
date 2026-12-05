# Қорытынды портфолио: 15 позиция бойынша тексеру (ЛЗ15)

Күйі: 05.12.2026, `main` `c49bd40`. Портфолиоға кіру нүктесі біреу — түбірдегі [README](../../README.md). Онда «5 минутта не көрсету керек» маршруты бар. Әр ЛЗ-дың толық сипаттамасы: [docs/labs/README.md](../labs/README.md).

## ЛЗ15 материалдары

| Файл | Мазмұны |
| --- | --- |
| [defence.md](defence.md) | 15 минуттық қорғау: уақыт бөлінісі, сөз мәтіні, 4 минуттық демо, запас нұсқа |
| [CampusService_LZ15_defence.pptx](CampusService_LZ15_defence.pptx) | Қорғау слайдтары (қазақша, 9 слайд, спикер жазбаларымен). Қайта жасау: [deck/build.js](deck/build.js) |
| [plan-vs-fact.md](plan-vs-fact.md) | Жоспар → факт → ауытқу → себеп → дереккөз; бизнес-кейс, тәуекелдер, «Бағдар» шешімі |
| [lessons-learned.md](lessons-learned.md) | Алынған сабақтар: не болды → не түсіндік → не өзгертеміз; ретроспективада растау керек тармақтар |
| [interview-kit.md](interview-kit.md) | Сұхбатқа дайындық: 90 секундтық әңгіме, жауаптар, мини-кейс, рубрика, сұрақтар, түйіндеме және профиль |

## Қолжетімділік

Репозиторий **жеке** (`private`). GitHub API бойынша 05.12.2026-да тексерілді.

Оқытушы сілтемелерді ашуы үшін:
1. Оқытушыны репозиторийге қосу керек (Settings → Collaborators, Read құқығы).
2. Шақыруды оқытушы қабылдауы керек.
3. Кемінде үш сілтемені оқытушының **өз аккаунтынан** тексеру керек: README, [docs/labs/README.md](../labs/README.md), осы файл.

Жеке репозиторий жасырын режимде ашылмайды, сондықтан тексеру тек оқытушының аккаунтынан мүмкін.

Сайт https://campusservice.onrender.com жалпыға ашық. Оны жасырын режимде тексеруге болады.

## Курстың 15 позициясы

Тізім курстың тақырыптық жоспарындағы «Итоговое портфолио студента» бөлімінен алынды.

Күйі:
- **Бар** — артефакт бар және дәлелі тексерілді.
- **Ішінара** — негізгі бөлігі бар, бірақ олқылық бар.
- **Жоқ** — артефакт жоқ.

| # | Позиция | ЛЗ | Артефакт | Дәлел | Күйі | Қалғаны |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Жоба жарғысы және TCO/ROI бизнес-кейсі | 3 | [finmodel.ods](../finmodel.ods) (02–04-парақтар: TCO, ROI, NPV, CoD); [plan-vs-fact.md, 2](plan-vs-fact.md#2-бизнес-кейс-жоспарланғаны-және-шын-мәнінде-белгілісі) | PR [#21](https://github.com/Noname2901/CampusService/pull/21); формулалар файлда | Ішінара | Жарғы жоқ. Барлық кіріс — допущение. ЛЗ3 және ЛЗ8 модельдері бір-біріне қайшы. |
| 2 | ADR журналы (≥ 3) | 2, 12 | [docs/adr/](../adr/): 0001–0005, [CR-01](../contracts/cr-01-bagdar-assistant.md) | 5 ADR, әрқайсысында контекст, қарастырылған нұсқалар және шешім бар | Бар | ADR-0002 Proposed (енгізбеу шешімі). ADR-0004-те «Салдарлар» бөлімі жоқ. |
| 3 | Стейкхолдерлер матрицасы және коммуникация жоспары | 4 | [stakeholders.md](../requirements/stakeholders.md), [communications.md](../requirements/communications.md) | PR [#22](https://github.com/Noname2901/CampusService/pull/22) | Бар | Стейкхолдерлермен нақты кездесулердің хаттамасы жоқ |
| 4 | Story map, трекердегі backlog, NFR | 4 | [story-map.png](../requirements/story-map.png), [backlog.md](../requirements/backlog.md), Issues #4–#14, #23–#30, [nfr.md](../requirements/nfr.md) (15 NFR) | PR [#22](https://github.com/Noname2901/CampusService/pull/22), [#31](https://github.com/Noname2901/CampusService/pull/31) | Ішінара | Сұхбаттар расталмаған ([interviews.md](../requirements/interviews.md)). 6 MVP Issue коды бар болса да ашық тұр. |
| 5 | WBS, релиз жоспары, тәуелділіктер, RACI | 5 | [wbs.md](../plan/wbs.md), [increments.md](../plan/increments.md), [dependencies.md](../plan/dependencies.md), [team-raci.md](../plan/team-raci.md), [capacity.md](../plan/capacity.md) | PR [#32](https://github.com/Noname2901/CampusService/pull/32) | Бар | Жоспар → факт: I1 +28 күн ([plan-vs-fact.md](plan-vs-fact.md)) |
| 6 | Monte Carlo болжамы (notebook) | 6 | [CampusService_LZ6.ipynb](../../notebooks/CampusService_LZ6.ipynb), [results/](../../results/) | PR [#33](https://github.com/Noname2901/CampusService/pull/33); seed = 42, қайталанады | Ішінара | Деректер — методичканың шартты қатары, команданың тарихы емес. Нақты throughput бойынша қайта есептелмеген. |
| 7 | RAID, қауіп моделі, compliance | 7 | [raid_log.md](../security/raid_log.md), [threat_model_stride.md](../security/threat_model_stride.md), [compliance_checklist.md](../security/compliance_checklist.md), [scan_results.md](../security/scan_results.md) | Коммит [6b607d7](https://github.com/Noname2901/CampusService/commit/6b607d7); Trivy, Gitleaks нәтижелері | Бар | RAID I-01 ескірген. R-16, R-20 іске асты, бірақ журналда белгіленбеген. |
| 8 | SoW, SLA/SLO, бюджет, юнит-экономика | 8 | [sow.md](../contracts/sow.md), [sla_slo.md](../sla/sla_slo.md), [budget_and_unit_economics.md](../finmodel/budget_and_unit_economics.md), [CampusService_budget.xlsx](../finmodel/CampusService_budget.xlsx) | Коммит [30ea4a9](https://github.com/Noname2901/CampusService/commit/30ea4a9) | Бар | Бюджет фактісі — N/D. SLO өлшенбеген. |
| 9 | 2 спринттің ағын метрикалары, ретроспектива хаттамалары | 9 | [sprint_plan.md](../sprints/sprint_plan.md), [retrospective.md](../sprints/retrospective.md), [flow_metrics.csv](../sprints/flow_metrics.csv); GitHub бойынша қайта есеп — [Sprint 1](../../pm/reports/2026-12-05/status_sprint-1.md), [Sprint 2](../../pm/reports/2026-12-05/status_sprint-2.md) | Коммиттер [9042cfe](https://github.com/Noname2901/CampusService/commit/9042cfe), [16b16f6](https://github.com/Noname2901/CampusService/commit/16b16f6); ЛЗ13 тексеруі | Ішінара | Спринттердің GitHub-та ізі жоқ. Кестеде қате бар. CFD және скриншоттар жоқ. |
| 10 | CI/CD және DORA дашборды | 10 | [ci.yml](../../.github/workflows/ci.yml), [dora/dashboard.md](../dora/dashboard.md), [dora_metrics.py](../../scripts/dora_metrics.py), [release-plan.md](../release/release-plan.md), [rollback-checklist.md](../release/rollback-checklist.md) | PR [#49](https://github.com/Noname2901/CampusService/pull/49); `main`-дағы CI 01–05.12: 18 сәтті | Ішінара | CFR, MTTR — N/D. Жақсартулардан кейін қайта есептеу 17.12.2026-да. |
| 11 | Тест жоспары, UAT хаттамасы, postmortem, runbook | 11 | [test-plan.md](../testing/test-plan.md), [uat-scenarios.md](../testing/uat-scenarios.md), [runbook.md](../testing/runbook.md), [postmortem-template.md](../testing/postmortem-template.md), [load-test-report.md](../testing/load/load-test-report.md) | PR [#50](https://github.com/Noname2901/CampusService/pull/50); 333 автотест | Ішінара | Сыртқы UAT өткізілмеді, 4/11 сценарий өтті. Postmortem тек үлгі. Runbook-ты бөтен адам тексермеген. |
| 12 | ИИ функциясының карточкасы, eval, инференс құны | 12 | [bagdar-lz12-report.md](../ai/bagdar-lz12-report.md), [evals/](../../evals/results.md), [cost.md](../../evals/results/2026-12-05/cost.md), [ADR-0002](../adr/0002-bagdar-category-suggestion.md) | PR [#51](https://github.com/Noname2901/CampusService/pull/51); шикі жауаптар, CI тесті | Ішінара | Тәуелсіз адам белгілеуі жоқ. Критерий орындалмады. |
| 13 | PM автоматтандыруы және тексеру журналы | 13 | [pm/](../../pm/README.md), [lz13-report.md](../pm/lz13-report.md), [inaccuracy_log.md](../../pm/reports/2026-12-05/inaccuracy_log.md) | PR [#52](https://github.com/Noname2901/CampusService/pull/52); [pm-status.yml](../../.github/workflows/pm-status.yml) | Ішінара | Уақыт үнемі «не измерена»: қолмен дайындаудың 3 замері жоқ. |
| 14 | WSJF, басшы дашборды, статус-есеп | 14 | [wsjf.md](../pm/wsjf.md), [dashboard.md](../pm/dashboard.md), [lz14-status-report.md](../pm/lz14-status-report.md), [lz14-report.md](../pm/lz14-report.md) | PR [#53](https://github.com/Noname2901/CampusService/pull/53) | Бар | Демеушімен рөлдік ойын — сценарий. Шешімнің мерзімі — 10.12.2026. |
| 15 | Алынған сабақтар және қорғау презентациясы | 15 | [lessons-learned.md](lessons-learned.md), [defence.md](defence.md), [слайдтар](CampusService_LZ15_defence.pptx) | Осы PR | Ішінара | Финалдық ретроспектива өткізілмеді. Демо репетициясы мен сұхбат симуляциясы өтпеді. |

**Курс тізімінен тыс ЛЗ1.** Вакансиялар талдауы, құзыреттер картасы және сәтсіз жоба талдауы репозиторийде жоқ ([labs/README.md](../labs/README.md#лз-1)).

## Ортақ өнім дәлелі

| Не | Қайда |
| --- | --- |
| Жұмыс істейтін сайт | https://campusservice.onrender.com (`/health/` → PostgreSQL) |
| Шығарылым хаттамасы | [protocol-7.1.md](../release/protocol-7.1.md) — NUR-2026-00005 «Жабылды» (иесінің растауы, скриншоттар жоқ) |
| Әзірлеу тарихы | PR [#34](https://github.com/Noname2901/CampusService/pull/34)–[#48](https://github.com/Noname2901/CampusService/pull/48) |
| Архитектура | [architecture.md](../architecture.md) |
