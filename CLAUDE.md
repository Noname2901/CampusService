# CLAUDE.md

CampusService — «Нұр» университетіне арналған техникалық өтінімдер веб-сервисі (Django + PostgreSQL, жоспарланған).

## Тіл

- Пайдаланушымен орыс тілінде сөйлесу.
- Жоба құжаттары — қазақ тілінде.
- Интерфейс: әдепкі тіл — қазақ тілі. Алты негізгі экран (кіру, өтінім беру, кезек, өтінім карточкасы, хабарлама, есеп) — kk, ru, en, басқару элементтері мен қате мәтіндерін қоса (NFR-10). Мәтіндер тек Django i18n арқылы.

## Қайда не оқу керек

Тапсырмаға қатысты бөлімді ғана оқу; барлық құжатты қатар ашпау.

| Тапсырма | Оқу |
| --- | --- |
| Кезеңнің мазмұны мен қабылдау шарты | [docs/product-plan.md](docs/product-plan.md), 7-бөлім |
| Негізгі сценарий және рөлдер | [docs/product-plan.md](docs/product-plan.md), 2–3-бөлімдер |
| Кеңейтулер (QR, «Бағдар», дедлайндар, ортақ чат және достар) | [docs/product-plan.md](docs/product-plan.md), 4-бөлім |
| Шығарылым критерийі (HTTPS, PostgreSQL, екі құрылғы) | [docs/product-plan.md](docs/product-plan.md), 7.1-бөлім |
| Тілдер және безендіру | [docs/product-plan.md](docs/product-plan.md), 5-бөлім |
| «Бағдар» бағалауы (ЛЗ-12): eval, метрикалар, құн, ADR | [docs/ai/bagdar-lz12-plan.md](docs/ai/bagdar-lz12-plan.md) |
| Нақты User Story және GWT критерийлері | [docs/requirements/issues/CS-xx.md](docs/requirements/issues/) |
| Барлық тарихтар тізімі | [docs/requirements/backlog.md](docs/requirements/backlog.md) |
| Өнімділік, қауіпсіздік, рөлдер, тілдер | [docs/requirements/nfr.md](docs/requirements/nfr.md), керекті NFR жолы |
| Өтінім мәртебелерінің ауысуы | [docs/requirements/workflow.md](docs/requirements/workflow.md) |
| Жоба шекарасы (scope) | [docs/contracts/sow.md](docs/contracts/sow.md), 3-бөлім |
| Хостинг, көшірмелер, құны | [docs/adr/0003-render-hosting.md](docs/adr/0003-render-hosting.md), `render.yaml` |
| Қауіпсіздік тәуекелдері | [docs/security/threat_model_stride.md](docs/security/threat_model_stride.md) |

## Код

- Django жобасы: `manage.py` (түбірде), `src/config/` (баптаулар), `src/core/`, `src/accounts/` (рөлдер, аудит), `src/campus/` (анықтамалықтар), `src/tickets/` (өтінімдер, тарих, хабарламалар, есеп), `src/templates/`, `src/locale/`.
- Интерфейс: `templates/base.html` → кірген пайдаланушыға `includes/app_shell_start.html` (бүйірлік мәзір, жоғарғы панель), қонаққа `includes/public_start.html`. Стильдер: `static/css/main.css` (токендер, формалар), `static/css/app.css` (қабық, кабинет, кезек). Кабинет деректері — `tickets/dashboard.py`. Аудитория паспорты мен QR — `campus/passport.py` (паспортта өтінімдер бойынша тек жалпы сан).
- Мәтін ұзын қазақ сөздерін ортасынан бөлмеуі керек: `overflow-wrap: anywhere` қолданбау.
- Рөл тек `accounts.services.set_role` арқылы өзгереді; беттерді `accounts.permissions.role_required` қорғайды.
- Email тек `mailer.outbox.enqueue` арқылы, өзгеріспен бір транзакцияда кезекке қойылады; тікелей `send_mail` шақырмау. Жіберу — `process_outbox` (gunicorn ішіндегі ағын, `manage.py send_outbox`). Дедлайндар — `src/deadlines/` (`deadlines.services` арқылы ғана сақталады). Шешім: [ADR-0004](docs/adr/0004-email-outbox.md).
- «Бағдар» ИИ-көмекшісі — `src/bagdar/` (тек оқу): өтінім деректері `tickets.services.visible_tickets` арқылы, модельге жіберілмейді; сайт туралы мәліметтер — `bagdar/knowledge.py` (жаңа мүмкіндік қосылса, жаңарту). Шешім: [ADR-0005](docs/adr/0005-bagdar-assistant.md).
- Өтінім мәртебесі мен жауапты тек `tickets.services` арқылы өзгереді: рұқсат жоқ — `PermissionDenied` (403), ауысу мүмкін емес — `TransitionError` (422).
- Іске қосу және тексеру командалары: README, «Жергілікті іске қосу» бөлімі.
- Тесттер: `docker compose exec web python manage.py test tests`. Қалпына келтіру жаттығуы: `./scripts/restore_drill.sh`.
- Production баптаулары тек орта айнымалылары арқылы (`DJANGO_HTTPS`, `DATABASE_URL`, `DJANGO_CLIENT_IP_HEADER`); жаңа айнымалы `render.yaml` пен `.env.example`-ге де қосылады.
- Жаңа интерфейс мәтіні: `{% translate %}` / `gettext`; аударманы `scripts/translations.py`-ға қосу, README «Аудармалар» бойынша `.po` және `.mo` жаңарту.

## Ережелер

- `main`-нан бөлек тармақ ашып, Pull Request жасау; `main`-ға біріктіруді иесі өзі орындайды.
- ЛЗ материалдарын (`docs/`, `data/`, `results/`, `notebooks/`, `slides/`) тапсырмасыз өзгертпеу.
- README-де расталғаны мен жоспарланғанын бөлек көрсету; тексерілмеген нәрсені орындалды деп жазбау.
- Құпияларды тек орта айнымалыларында сақтау (NFR-06, NFR-13).
- SoW шекарасынан тыс функциялар Change Request арқылы ғана қосылады.
