# Қорғау памяткасы

Күйі: 05.12.2026. Әр термин бір жолда: **мағынасы → CampusService-те қалай қолданылды → GitHub-та қайда көрсету**. Толық тізім мен олқылықтар: [README.md](README.md) (портфолио). Тек орындалған немесе ішінара орындалған ЛЗ-лар кірді; ЛЗ14 репозиторийде әлі жоқ.

## ЛЗ 1–3. Жоба, жеткізу моделі, қаржы

- **Жоба шекарасы (scope)** — не кіреді, не кірмейді → өтінім беру, кезек, мәртебе, хабарлама, есеп; QR, «Бағдар», дедлайн, чат — кеңейтулер → [product-plan.md](../product-plan.md), Issue [#1](https://github.com/Noname2901/CampusService/issues/1).
- **Жеткізу моделі** — жұмысты қалай жоспарлап, жеткіземіз → гибридті модель: семестрлік кезеңдер тұрақты, ішінде бейімделетін backlog және GitHub Projects → [ADR-001](../adr/0001-model-postavki.md), [салыстыру](../../delivery-model-case-comparison.md).
- **ADR (Architecture Decision Record)** — шешімнің контексті, нұсқалары, салдары жазылған қысқа құжат → бес ADR: жеткізу моделі, Render хостингі, email outbox, «Бағдар» көмекшісі, санат ұсынысы → [docs/adr/](../adr/).
- **TCO / бюджет** — иелену құны: хостинг, жұмыс, тәуекел резерві → 12 айлық бюджет және 3 жылдық TCO → [budget_and_unit_economics.md](../finmodel/budget_and_unit_economics.md), [xlsx](../finmodel/CampusService_budget.xlsx).

## ЛЗ 4. Талаптар

- **User Story** — «рөл ретінде … қалаймын, себебі …» → CS-01…CS-18 → [backlog.md](../requirements/backlog.md).
- **GWT (Given/When/Then)** — тексерілетін қабылдау критерийі → әр тарихта → [issues/](../requirements/issues/).
- **INVEST** — жақсы тарихтың белгілері → backlog тексерілді → [invest.md](../requirements/invest.md).
- **Story map** — пайдаланушы жолы бойынша тарихтардың картасы → [story-map.png](../requirements/story-map.png).
- **NFR** — функционалдық емес талап (жылдамдық, қауіпсіздік, тіл) → NFR-01…NFR-15, мысалы NFR-10 (kk/ru/en) → [nfr.md](../requirements/nfr.md).

## ЛЗ 5. Жоспарлау

- **WBS** — жұмыстың иерархиялық бөлінуі → [wbs.md](../plan/wbs.md), [сөздігі](../plan/wbs-dictionary.md).
- **Инкремент / релиз жоспары** — бөлек жеткізілетін бөліктер → 1–3-кезеңдер және кеңейтулер → [increments.md](../plan/increments.md).
- **Тәуелділіктер** — қай жұмыс қайсысын күтеді → [dependencies.md](../plan/dependencies.md).
- **RACI** — кім орындайды, жауап береді, кеңеседі, хабардар болады → [team-raci.md](../plan/team-raci.md).

## ЛЗ 6. Болжам

- **Throughput** — уақыт бірлігінде аяқталған жұмыс саны → тарихи деректер → [data/](../../data/).
- **Monte Carlo** — өткен throughput-тан кездейсоқ іріктеп, мерзімнің ықтималдық үлестірімін алу → P50/P85 мерзімдер → [notebook](../../notebooks/CampusService_LZ6.ipynb), [results/](../../results/).

## ЛЗ 7. Қауіпсіздік

- **STRIDE** — қауіп түрлері: Spoofing, Tampering, Repudiation, Information disclosure, DoS, Elevation of privilege → [threat_model_stride.md](../security/threat_model_stride.md).
- **RAID log** — тәуекелдер, болжамдар, мәселелер, тәуелділіктер → [raid_log.md](../security/raid_log.md).
- **Trivy / Gitleaks** — образдағы осалдықтар мен кодтағы құпияларды сканерлеу → [scan_results.md](../security/scan_results.md).

## ЛЗ 8. Келісімшарт және SLA

- **SoW** — жұмыс көлемі мен шекарасы, шекарадан тыс — Change Request → [sow.md](../contracts/sow.md), [CR-01](../contracts/cr-01-bagdar-assistant.md).
- **SLA / SLO / SLI** — уәде / ішкі мақсат / өлшенетін көрсеткіш → [sla_slo.md](../sla/sla_slo.md).
- **Юнит-экономика** — бір өтінімнің немесе пайдаланушының құны → [budget_and_unit_economics.md](../finmodel/budget_and_unit_economics.md).

## ЛЗ 9. Ағын (ішінара)

- **WIP limit** — бір мезгілдегі жұмыс шегі → [workflow.md](../sprints/workflow.md).
- **DoR / DoD** — жұмысқа алуға дайын / аяқталды деген келісім → [workflow.md](../sprints/workflow.md).
- **Lead time, cycle time, CFD** — ағын метрикалары → кесте құрылған, бірақ күндер толтырылмаған → [flow_metrics.csv](../sprints/flow_metrics.csv). Қорғауда осы олқылықты ашық айту.

## ЛЗ 10. CI/CD және DORA

- **CI** — әр PR-да автоматты тест → екі job: Django тесттері (PostgreSQL) және Docker Compose → [ci.yml](../../.github/workflows/ci.yml).
- **CD** — `main`-ға merge-ден кейін Render автоматты түрде deploy жасайды → [ADR-0003](../adr/0003-render-hosting.md).
- **DORA** — deployment frequency, lead time, change failure rate, MTTR → 5,5 deploy/күн, lead time медианасы 3,5 мин; CFR/MTTR — N/D → [dashboard.md](../dora/dashboard.md), [скрипт](../../scripts/dora_metrics.py).
- **Rollback** — алдыңғы нұсқаға қайту → [rollback-checklist.md](../release/rollback-checklist.md).

## ЛЗ 11. Тестілеу

- **Тест пирамидасы** — unit / интеграциялық / E2E → 325 автоматты тест → [test-plan.md](../testing/test-plan.md), [tests/](../../tests/).
- **UAT** — пайдаланушының қабылдау тесті → 11 сценарий; басқа команда әлі өткізбеді → [uat-scenarios.md](../testing/uat-scenarios.md).
- **Жүктеме тесті, p95** — сұраулардың 95%-ы осы уақыттан жылдам → NFR-02 өтті, NFR-01/03 өтпеді → [load-test-report.md](../testing/load/load-test-report.md).
- **Runbook / postmortem** — ақауда не істеу / ақаудан кейін кінәсіз талдау → [runbook.md](../testing/runbook.md), [postmortem үлгісі](../testing/postmortem-template.md).

## ЛЗ 12. «Бағдар»: ИИ функциясын бағалау

Функция: өтінім мәтінінен алты санаттың бірін ұсыну (computer, projector, network, audio, printer, other). Пайдаланушы ұсынысты тексеріп, қажет болса өзгертеді. Толық: [есеп](../ai/bagdar-lz12-report.md), [results.md](../../evals/results.md).

- **Baseline** — модельмен салыстыратын қарапайым әдіс → кілт сөздер ережелері: v1 (19 ереже, macro-F1 0,96) және иесінің ескі 24 ережесі (жаңа жиында 0,65) → [rules.py](../../evals/rules.py), [legacy_github/](../../evals/legacy_github/README.md).
- **TF-IDF** — сөздің (мұнда — 2–5 әріп тізбегінің) мәтіндегі салмағы; үстіне логистикалық регрессия → 60 оқыту мысалында үйретілді, macro-F1 0,69 → [run.py](../../evals/run.py), [train.jsonl](../../evals/train.jsonl).
- **Eval-жиын** — модель көрмеген, эталоны бар тексеру мысалдары → 36 мысал kk/ru/en, 6 күрделі; мәтінді де, эталонды да Claude Code жазды, тәуелсіз адам белгілеуі жоқ → [dataset.jsonl](../../evals/dataset.jsonl).
- **Data leakage (утечка)** — тексеру мысалдарының оқытуға немесе промптқа түсуі → id, қалыпталған мәтін және 3-грам ұқсастығы (< 0,5) тексеріледі; few-shot тек train-нен → [leakage.py](../../evals/leakage.py), [тест](../../tests/test_bagdar_eval.py).
- **Accuracy** — дұрыс жауаптардың үлесі → 7B few-shot: 35/36 = 97,2% → [metrics.md](../../evals/results/2026-12-05/metrics.md).
- **Precision** — «X» деп ұсынылғандардың ішінде шын X үлесі → әр санат бойынша кестеде.
- **Recall** — шын X-тің ішінде табылғанының үлесі → сонда.
- **F1** — precision мен recall-дың гармоникалық ортасы → сонда.
- **Macro-F1** — алты санаттың F1 орташасы; аз санат та тең салмақпен → негізгі метрика, шегі ≥ 0,80.
- **Confusion matrix** — эталон × болжам кестесі, қате қай санатқа кететінін көрсетеді → мысалы `e06` «Пернетақта…» → network → [metrics.md](../../evals/results/2026-12-05/metrics.md).
- **Zero-shot** — мысалсыз, тек нұсқаумен сұрау → 3B: 0,94, 7B: 0,96 → [prompts/](../../evals/prompts/README.md).
- **Few-shot** — промптқа әр санаттан бір мысал қосу → 7B: 0,98.
- **Abstention (бас тарту)** — сенімсіз болса «unknown» деп ұсынбау → ереже қосылды, бірақ бір рет те іске қосылмады (coverage 100%) — бұл нәтиже ретінде жазылды.
- **Latency** — бір жауаптың уақыты → CPU-да 3B ≈ 1,2–1,4 с, 7B ≈ 2,5–2,7 с → [metrics.md](../../evals/results/2026-12-05/metrics.md).
- **Құн және бұрылу нүктесі** — API айына $0,13 (10× → $1,32); өз сервер кемінде $85/ай; өз сервер ≈ 0,64–2,2 млн сұраудан бастап тиімді → [cost.md](../../evals/results/2026-12-05/cost.md).
- **Human-in-the-loop** — соңғы шешімді адам қабылдайды → ұсыныс тек алдын ала толтырылады, пайдаланушы өзгерте алады; ИИ белгісі kk/ru/en → [тәуекелдер карточкасы](../ai/bagdar-lz12-report.md).
- **Қабылдау критерийі** — macro-F1 ≥ 0,80 **және** әр санатта ережелерден төмен емес → расталмады: `computer` барлық модельде ережелерден төмен.
- **ADR** — шешім: әзірге енгізбейміз; тәуелсіз белгілеу, санатты түзету әрекеті (CR) және критерий орындалса — өз сервердегі 7B → [ADR-0002](../adr/0002-bagdar-category-suggestion.md) (Proposed).
- **Ескі прогонның шектеуі** — 36 ағылшынша GitHub issue-да 97,2% тұйық тексеру: іздеу сөзі ережеде де бар, эталон адамдікі емес → [legacy_github/README.md](../../evals/legacy_github/README.md).

## ЛЗ 13. PM статус-есебін автоматтандыру

Процесс: GitHub деректерінен жоба жетекшісіне статус-есеп. Толық: [ЛЗ13 есебі](../pm/lz13-report.md), [нұсқаулық](../../pm/README.md).

- **Процесті таңдау** — жиі, қолмен еңбегі көп, қатесі арзан, тексеру оңай процесті таңдау → статус-есеп таңдалды; мерзімді бағалау (модель сенімді қателеседі) және «ілініп қалған тапсырмалар» (тақтадағы сүзгі жеткілікті) қабылданбады → [есеп, 1-бөлім](../pm/lz13-report.md#1-процесті-таңдау).
- **«Сандарды скрипт, мәтінді модель»** — модель санамайды, тек дайын фактілердің айналасына мәтін жазады → `facts` командасы issue, PR, коммит, тақта ауысуларын есептейді → [status_report.py](../../pm/status_report.py).
- **Фактілер сөздігі** — модельге берілетін жалғыз дереккөз → `facts_sprint-1.json`; модельге тек сандар мен issue/PR тақырыбы барады → [facts_sprint-1.json](../../pm/reports/2026-12-05/facts_sprint-1.json).
- **Промпт шаблоны** — рөл, адресат, дереккөз, көлем шегі, сан/күн ойлап таппау, бағалау сөзіне тыйым, «дерек жоқ» ережесі → v1 (архивтегі) және v2 (журнал бойынша) → [prompts/](../../pm/prompts/).
- **Жергілікті модель (Ollama)** — тегін, деректер компьютерден шықпайды → Qwen2.5 3B және 7B, `temperature 0` → [шикі жауаптар](../../pm/reports/2026-12-05/raw7b/).
- **Кесте бойынша іске қосу (Actions cron)** — апта сайын автоматты → дүйсенбі 09:17 Алматы, тегін runner, модельсіз фактілер кестесі → [pm-status.yml](../../.github/workflows/pm-status.yml).
- **Сплошной тексеру** — әр тұжырым дереккөзбен салыстырылады, іріктеп емес → 12 черновик, барлық тұжырым → [inaccuracy_log.md](../../pm/reports/2026-12-05/inaccuracy_log.md).
- **Мағыналық және стилистикалық қате** — бірінші мағынаны өзгертеді (ойдан сан, күн, келісім; 0 орнына «дерек жоқ»), екіншісі тек сөз → мысал: «Келісім: 25 Октябрь, 16:00» — мағыналық, «Сәтті келісімдер!» — стилистикалық.
- **Қате үлесі** — мағыналық қате / тексерілген тұжырым → 7B: v1 52%, v2 24%; 3B төмен, бірақ JSON қайталады; түзетусіз жарамды 0/12.
- **Архивті қайталау** — бұрынғы нәтижені сол кодпен қайта алу → `sprint.py` бірдей нәтиже берді, бірақ кестенің өзінде қате (цикл 3,2, WIP) және GitHub-пен расталмайды → [журнал, 3-бөлім](../../pm/reports/2026-12-05/inaccuracy_log.md#3-архивтегі-есептер-және-word-есеп-лз13).
- **Таза үнем** — қолмен − (генерация + тексеру + түзету); өтелу = әзірлеу / апталық үнем → замер жоқ, сондықтан **«не измерена»**; Word-есептегі 17 мин/апта — жорамал → [timing_protocol.md](../../pm/timing_protocol.md), [savings.py](../../pm/savings.py).
- **Тыйым салынған деректер** — дербес деректер, өтінім мәтіндері, токендер, код, адамдарды бағалау модельге берілмейді → [pm/README.md](../../pm/README.md#модельге-беруге-тыйым-салынған-деректер).
- **ЖИ қолдануын ашу** — әр есептің соңында: қай модель, не үшін, кім тексерді → [status_sprint-1.md](../../pm/reports/2026-12-05/status_sprint-1.md).
- **Қорытынды** — модель мәтіні пайда бермеді; жұмыс режимі — модельсіз фактілер кестесі; үнем туралы шешім замерден кейін.

## Демонстрация реті

1. **Сайт** — https://campusservice.onrender.com: кіру, өтінім беру, кезек, өтінім карточкасы, тіл ауыстыру.
2. **ЛЗ тізімі** — [docs/labs/README.md](README.md): жылдам навигация кестесі, әр ЛЗ-ның «Қалғаны» тармағы.
3. **Код және дәлелдер** — `src/tickets/services.py` (мәртебе тек сервис арқылы), [ci.yml](../../.github/workflows/ci.yml) және соңғы CI run, [DORA дашборды](../dora/dashboard.md), [тест жоспары](../testing/test-plan.md).
4. **ЛЗ-12 нәтижелері** — [есеп](../ai/bagdar-lz12-report.md) → [metrics.md](../../evals/results/2026-12-05/metrics.md) (кесте, confusion matrix, қателер) → [cost.md](../../evals/results/2026-12-05/cost.md) → [ADR-0002](../adr/0002-bagdar-category-suggestion.md). Қайта іске қосу командасы: [evals/results.md](../../evals/results.md).
5. **ЛЗ13** — [есеп](../pm/lz13-report.md) → [Sprint 1 есебі](../../pm/reports/2026-12-05/status_sprint-1.md) → [журнал](../../pm/reports/2026-12-05/inaccuracy_log.md) → [workflow](../../.github/workflows/pm-status.yml).
