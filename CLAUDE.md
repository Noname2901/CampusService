# CLAUDE.md

CampusService — «Нұр» университетіне арналған техникалық өтінімдер веб-сервисі (Django + PostgreSQL, жоспарланған).

## Тіл

- Пайдаланушымен орыс тілінде сөйлесу.
- Жоба құжаттары мен интерфейс мәтіндері — қазақ тілінде.

## Қайда не оқу керек

Тапсырмаға қатысты бөлімді ғана оқу; барлық құжатты қатар ашпау.

| Тапсырма | Оқу |
| --- | --- |
| Кезеңнің мазмұны мен қабылдау шарты | [docs/product-plan.md](docs/product-plan.md), 7-бөлім |
| Негізгі сценарий және рөлдер | [docs/product-plan.md](docs/product-plan.md), 2–3-бөлімдер |
| Кеңейтулер (QR, «Бағдар», дедлайндар, чат) | [docs/product-plan.md](docs/product-plan.md), 4-бөлім |
| Интерфейс және анимациялар | [docs/product-plan.md](docs/product-plan.md), 5-бөлім |
| Нақты User Story және GWT критерийлері | [docs/requirements/issues/CS-xx.md](docs/requirements/issues/) |
| Барлық тарихтар тізімі | [docs/requirements/backlog.md](docs/requirements/backlog.md) |
| Өнімділік, қауіпсіздік, рөлдер, тілдер | [docs/requirements/nfr.md](docs/requirements/nfr.md), керекті NFR жолы |
| Өтінім мәртебелерінің ауысуы | [docs/requirements/workflow.md](docs/requirements/workflow.md) |
| Жоба шекарасы (scope) | [docs/contracts/sow.md](docs/contracts/sow.md), 3-бөлім |
| Қауіпсіздік тәуекелдері | [docs/security/threat_model_stride.md](docs/security/threat_model_stride.md) |

## Ережелер

- `main`-нан бөлек тармақ ашып, Pull Request жасау; `main`-ға біріктіруді иесі өзі орындайды.
- ЛЗ материалдарын (`docs/`, `data/`, `results/`, `notebooks/`, `slides/`) тапсырмасыз өзгертпеу.
- README-де расталғаны мен жоспарланғанын бөлек көрсету; тексерілмеген нәрсені орындалды деп жазбау.
- Құпияларды тек орта айнымалыларында сақтау (NFR-06, NFR-13).
- SoW шекарасынан тыс функциялар Change Request арқылы ғана қосылады.
