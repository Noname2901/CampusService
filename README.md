# CampusService

«Нұр» университетіне (ойдан шығарылған оқу орны, 7 корпус) арналған техникалық өтінімдер веб-сервисі.

Студент немесе оқытушы аудитория мен жабдықты тауып, ақау туралы өтінім береді. Әкімші өтінімге IT маманын тағайындайды, маман жауап береді, ал өтінім авторы шешімді растайды немесе өтінімді қайта ашады.

Толық сипаттама мен әзірлеу кезеңдері: [docs/product-plan.md](docs/product-plan.md).

## Жобаның күйі

### Репозиторийде расталғаны

- ЛЗ1–ЛЗ9 құжаттары мен артефакттары (төмендегі тізім).
- 18 User Story (CS-01–CS-18) және 15 функционалдық емес талап.
- GitHub Issue үлгілері (`.github/ISSUE_TEMPLATE`).
- ЛЗ6 болжамының деректері, ноутбугы және нәтижелері.

### Әзірге жоқ

- Іске қосылатын қосымша: `src/` папкасы бос (тек `.gitkeep`).
- Автоматты тесттер: `tests/` папкасы бос (тек `.gitkeep`).
- CI және серверге орналастыру.

### Жоспарланғаны

1. **v0.1 — бірінші жұмыс шығарылымы:** Django, PostgreSQL, тіркеу, рөлдер және өтінімнің толық циклі.
2. **Тұрақты серверге орналастыру:** жалпыға ашық HTTPS сілтемесі, ноутбук өшірулі кезде телефоннан тексеру.
3. **Кеңейтулер:** QR коды бар аудитория паспорты, «Бағдар» көмекшісі, email-еске салғышы бар жеке дедлайндар, достар және ортақ чат.

Интерфейс қазақ тілінде, адаптивті; кіру бетінде бөлшектерден тұратын интерактивті ми силуэті болады.

## Құжаттар

| Тақырып | Файл |
| --- | --- |
| Өнім жоспары және кезеңдер | [docs/product-plan.md](docs/product-plan.md) |
| Талаптарға шолу (ЛЗ4) | [docs/requirements/README.md](docs/requirements/README.md) |
| Backlog және User Story | [docs/requirements/backlog.md](docs/requirements/backlog.md), [issues/](docs/requirements/issues/) |
| Функционалдық емес талаптар | [docs/requirements/nfr.md](docs/requirements/nfr.md) |
| Өтінім мәртебелері | [docs/requirements/workflow.md](docs/requirements/workflow.md) |
| Жеткізу моделі (ADR-001) | [docs/adr/0001-model-postavki.md](docs/adr/0001-model-postavki.md) |
| WBS, инкременттер, capacity (ЛЗ5) | [docs/plan/](docs/plan/) |
| Throughput және Monte Carlo болжамы (ЛЗ6) | [README_LZ6.txt](README_LZ6.txt), [notebooks/](notebooks/), [results/](results/) |
| Қауіпсіздік: STRIDE, RAID, сканерлеу (ЛЗ7) | [docs/security/](docs/security/) |
| SoW, SLA/SLO, бюджет (ЛЗ8) | [docs/contracts/sow.md](docs/contracts/sow.md), [docs/sla/sla_slo.md](docs/sla/sla_slo.md), [docs/finmodel/](docs/finmodel/) |
| Спринттер және ағын метрикалары (ЛЗ9) | [docs/sprints/](docs/sprints/) |

## Жұмыс тәртібі

- Әр жұмыс `main`-нан бөлек тармақта жасалады және Pull Request арқылы тексеріледі.
- `main`-ға біріктіруді жоба иесі орындайды.
- Құпия кілттер мен парольдер репозиторийге енгізілмейді.

## Тарих туралы ескерту

ЛЗ8–ЛЗ9 кезінде басты бетте уақытша QuestPlanner жобасының сипаттамасы тұрды. Енді басты бет CampusService-ке қайтарылды. Бұрынғы README нұсқасы `backup-campusservice-before-questplanner-2026-11-04` тармағында және Git тарихында сақталған.

## Автор

Ауезханов Нурсейит, АЖ-47
Л.Н. Гумилев атындағы Еуразия ұлттық университеті, 2026
