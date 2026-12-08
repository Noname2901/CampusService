# ЛЗ 1–15: команда мүшелерінің үлесі

Күйі: 08.12.2026, `main` `1aeb55d`. Бұл бет «Мына ЛЗ-да сен не істедің?» деген сұраққа дәлелмен жауап беру үшін жасалды.

**Ереже:** ұяшыққа нақты жұмыс жазылады, мүмкіндігінше дәлелмен: PR, коммит, файл немесе тест нәтижесі. Әр қатысушы өз ұяшығын өз GitHub аккаунтынан толтырады. Сонда GitHub-та кім өзгерткені автоматты көрінеді (төменде, 3-бөлім).

## 1. Рөлдер

| | ЛЗ5 жоспары ([team-raci.md](../plan/team-raci.md)) | Қорғаудағы рөл (08.12.2026) |
| --- | --- | --- |
| Нурсейит | Тимлид, PM және әзірлеуші | PM / Team Lead + Developer (backend, DevOps) |
| Нұрлыбек | Бизнес-аналитик және әзірлеуші | Business Analyst + QA / Documentation |
| Қуаныш | Сапа және техникалық тексеру | Командада жоқ |

ЛЗ5 жоспары үш адамға құрылған. Қуаныш командадан шыққаннан кейін QA мен құжаттама бағыты Нұрлыбекке берілді. Capacity екі адамға қайта есептелмеген. Бұл [ЛЗ15 есебінде](../portfolio/lz15-report.md) ауытқу ретінде көрсетілген.

## 2. Кесте

«ИИ-көмекшімен» деген белгі: коммиттің авторы — Claude Code. Тапсырманы, тексеруді және `main`-ға біріктіруді Нурсейит жасады (PR-ды ашқан және біріктірген — `Noname2901`).

| ЛЗ | Артефакт | Нурсейиттің үлесі | Нұрлыбектің үлесі | Дәлел |
| --- | --- | --- | --- | --- |
| 1 | [Нарық талдауы](lz01-market-analysis.md) | Word есебі; репозиторийге көшірмесі ИИ-көмекшімен жасалды | Өз құзыреттер картасы; жоба карточкасын талқылау¹ | [PR #77](https://github.com/Noname2901/CampusService/pull/77) |
| 2 | [ADR-0001](../adr/0001-model-postavki.md), Issue, Projects | Жұмыс кеңістігі, ADR, Issue үлгілері | Жеткізу модельдерін салыстыруды талқылау; Issue-лерді тексеру¹ | [PR #16](https://github.com/Noname2901/CampusService/pull/16)–[#20](https://github.com/Noname2901/CampusService/pull/20) |
| 3 | [Бизнес-кейс](lz03-business-case.md), [қаржы моделі](../finmodel.ods) | Қаржы моделі, Word есебі | Баламаларды іздеу (Freshdesk, open-source); стейкхолдерлерге пайданы сипаттау; сандарды тексеру¹ | [PR #21](https://github.com/Noname2901/CampusService/pull/21), [PR #77](https://github.com/Noname2901/CampusService/pull/77) |
| 4 | [backlog.md](../requirements/backlog.md), [nfr.md](../requirements/nfr.md), CS-01…CS-18 | Талаптар, User Story, NFR | Стейкхолдерлер матрицасы; сұхбат сұрақтары; User Story мен GWT критерийлері¹ | [PR #22](https://github.com/Noname2901/CampusService/pull/22), [PR #31](https://github.com/Noname2901/CampusService/pull/31) |
| 5 | [wbs.md](../plan/wbs.md), [team-raci.md](../plan/team-raci.md) | WBS, релиз жоспары, тәуелділіктер, RACI | WBS 1.5.1 (нұсқаулық) және D5 (UAT қатысушылары) бойынша жауапты; RACI-ді талқылау¹ | [PR #32](https://github.com/Noname2901/CampusService/pull/32) |
| 6 | [Monte Carlo ноутбугы](../../notebooks/CampusService_LZ6.ipynb) | Симуляция және болжам | Болжамды тапсырыс берушіге түсіндіру; слайд мәтіні¹ | [PR #33](https://github.com/Noname2901/CampusService/pull/33) |
| 7 | [raid_log.md](../security/raid_log.md), [threat_model_stride.md](../security/threat_model_stride.md) | RAID, STRIDE, сканерлеу нәтижелері | Тәуекелдерді анықтау (RAID); рөлдер бойынша қорғанысты тексеру¹ | [`6b607d7`](https://github.com/Noname2901/CampusService/commit/6b607d7) |
| 8 | [sow.md](../contracts/sow.md), [sla_slo.md](../sla/sla_slo.md) | SoW, SLA/SLO, бюджет | SLA/SLO және юнит-экономика бөлімдері; хостинг нұсқаларын салыстыру¹ | [`30ea4a9`](https://github.com/Noname2901/CampusService/commit/30ea4a9) |
| 9 | [sprint_plan.md](../sprints/sprint_plan.md) | Спринт симуляциясы, Projects экспорты | Тақта, DoR/DoD; ретроспектива хаттамасы¹ | [`9042cfe`](https://github.com/Noname2901/CampusService/commit/9042cfe), [`16b16f6`](https://github.com/Noname2901/CampusService/commit/16b16f6) |
| 10 | [ci.yml](../../.github/workflows/ci.yml), [DORA дашборды](../dora/dashboard.md) | CI/CD, Render deploy, DORA (ИИ-көмекшімен) | Тест нәтижелерін және backup/restore хаттамасын қарау¹ | [PR #49](https://github.com/Noname2901/CampusService/pull/49) |
| 11 | [Тест жоспары](../testing/test-plan.md), [UAT сценарийлері](../testing/uat-scenarios.md) | Тест жоспары, UAT, runbook (ИИ-көмекшімен) | UAT сценарийлері; сайтты қолмен тестілеу¹ | [PR #50](https://github.com/Noname2901/CampusService/pull/50), [PR #70](https://github.com/Noname2901/CampusService/pull/70) |
| 12 | [ЛЗ12 есебі](../ai/bagdar-lz12-report.md), [eval нәтижелері](../../evals/results.md) | Eval, құн, ADR-0002 (ИИ-көмекшімен) | Eval мысалдарын тексеру¹ | [PR #51](https://github.com/Noname2901/CampusService/pull/51) |
| 13 | [pm/README.md](../../pm/README.md), [ЛЗ13 есебі](../pm/lz13-report.md) | Статус-есепті автоматтандыру (ИИ-көмекшімен) | Статус-есеп черновиктерін тексеру¹ | [PR #52](https://github.com/Noname2901/CampusService/pull/52) |
| 14 | [wsjf.md](../pm/wsjf.md), [статус-есеп](../pm/lz14-status-report.md) | WSJF, дашборд, статус-есеп (ИИ-көмекшімен) | WSJF бағалауы; статус-есеп мәтіні¹ | [PR #53](https://github.com/Noname2901/CampusService/pull/53) |
| 15 | [ЛЗ15 есебі](../portfolio/lz15-report.md) | Қорғау материалдары, жоспар → факт (ИИ-көмекшімен) | Демо сценарийі; өз сабақтары мен 90 секундтық әңгімесі¹ | [PR #54](https://github.com/Noname2901/CampusService/pull/54), [PR #77](https://github.com/Noname2901/CampusService/pull/77) |

¹ **Команданың бағасы: екі қатысушының да үлесі көп.** 08.12.2026 дейінгі коммиттер Нурсейиттің аккаунтынан (кейінгі ЛЗ-лар ИИ-көмекшімен). Нұрлыбектің бағанын Нұрлыбек өзі растап, өз GitHub аккаунтынан енгізді. ЛЗ5 мен WBS бойынша Нұрлыбекке бекітілген жұмыстар: [reports-verification.md](reports-verification.md), «Нұрлыбек өзі орындап, қорғауда түсіндіруі керек» бөлімі.

## 3. Өз үлесін қалай қосу керек

GitHub коммиттің авторын коммиттегі email бойынша көрсетеді. Үлес сіздің атыңызбен көрінуі үшін:

1. Репозиторий иесі сізді collaborator ретінде қосады (Settings → Collaborators). Шақыруды қабылдаңыз.
2. **Ең оңай жол — GitHub сайты.** Файлды ашып, қарындаш белгісін басыңыз. Өзгерткен соң «Create a new branch» таңдап, Pull Request ашыңыз. Мұнда автор автоматты түрде сіз боласыз.
3. **VS Code арқылы** жұмыс істесеңіз, алдымен GitHub аккаунтыңыздағы email-ді баптаңыз:

   ```bash
   git config user.name "Атыңыз Тегіңіз"
   git config user.email "github-тағы-email@example.com"
   ```

4. Өзгерісті бөлек тармақта жасап, Pull Request ашыңыз. `main`-ға тікелей жазбаңыз. Біріктіруді репозиторий иесі жасайды.
5. Осы беттегі өз ұяшығыңызға не жасағаныңызды бір сөйлеммен жазып, PR сілтемесін «Дәлел» бағанына қосыңыз.

Тексеру: PR-дағы «Commits» қойындысында және файлдың «History» бетінде сіздің аватарыңыз көрінуі керек. Аватар орнында сұр белгі тұрса, email аккаунтқа байланбаған.

Word есептері репозиторийден тыс тапсырылады. Олардың авторлығын GitHub көрсетпейді.
