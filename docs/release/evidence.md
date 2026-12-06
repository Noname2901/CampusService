# Техникалық витрина: дәлелдер

Күйі: 06.12.2026, `main` `ca9695a` (PR #66 біріктірілгені). Бетте тек бар дәлелдер бар. Әр дәлелдің жанында оның қайдан алынғаны және нені растамайтыны жазылған. Жетіспейтін скриншоттар соңғы бөлімде көрсетілген.

Скриншоттарда адрестер, құпиясөздер, кілттер мен дерекқорға қосылу жолдары жоқ. Карточкадағы аты-жөндер — жергілікті демо деректер, нақты адамдар емес.

Архитектура: [docs/architecture.md](../architecture.md). Шығарылым хаттамасы: [protocol-7.1.md](protocol-7.1.md).

## 1. CI жасыл

| Не | Нәтиже |
| --- | --- |
| Коммит | `main` `ca9695a` (PR #66, CS-15) |
| Run | [Actions run 47664839889](https://github.com/Noname2901/CampusService/actions/runs/47664839889), push, 06.12.2026 |
| «Django тесттері (PostgreSQL)» | success: 497 тест, OK |
| «Docker Compose және деректердің сақталуы» | success: деректер қайта іске қосудан кейін сақталды; `restore_drill.sh` → `restore_check: ok`; контейнерде 497 тест, OK (17 өткізілді) |

Дерек көзі — GitHub API (`actions/runs`, `jobs`, job журналдары). Репозиторий жеке, сондықтан Actions бетінің скриншотын тек жоба иесі түсіре алады: `01-ci-green.png` әлі қосылмаған.

## 2. Render Live

**Production жауабы, 06.12.2026, 20:55 (Asia/Almaty).** `GET /health/` HTTPS арқылы `{"status": "ok", "database": "postgresql"}` қайтарады: сайт жұмыс істеп тұр және PostgreSQL-ге қосылған.

![/health/ жауабы production-да](evidence/02-health-production.jpg)

**Render Events, 03.12.2026.** `campusservice` web service: Docker, `Blueprint managed`, `main` → `3107201` **Live**. Тізімде merge-ден кейінгі «New commit via Auto-Deploy» оқиғалары көрінеді.

![Render Events: Live, Blueprint managed](../dora/screenshots/render-events-1-dec03.png)

Шектеу: бұл скриншот 03.12.2026-дағы күйді көрсетеді. `ca9695a` коммитінің Live екенін растайтын Render скриншоты әлі жоқ. `/health/` жауабында коммит көрсетілмейді.

## 3. Тестілік өтінімнің карточкасы фотомен (CS-15)

Әкімші NUR-2026-05144 өтінімін ашқан, тілі RU, экран ені 1440 px. Карточкада «Фото неисправности» блогы бар. Фото `/requests/<id>/photo/` арқылы беріледі: алдымен өтінімді көру құқығы тексеріледі, тікелей сілтеме жоқ.

![Өтінім карточкасы фотомен](evidence/03-ticket-photo-1440-ru.jpg)

Дерек көзі: жергілікті Docker Compose, PR #66-ны тексеру, 06.12.2026. Деректер демо, қойма жергілікті. **Production-да (R2, `ticket-photos/` префиксі) фото жүктеу әлі тексерілмеген.** CI-да R2 жолын `PhotoOnS3Tests` тесті S3 эмуляторымен тексереді.

## 4. Көшірмеден қалпына келтіру (`restore_check`)

**Render, 06.12.2026** ([PR #67](https://github.com/Noname2901/CampusService/pull/67), Draft, әлі біріктірілмеген). Жоба иесі Render Shell нәтижесін берді. Қалпына келтіру бөлек `campusservice-restore-check` дерекқорына (PostgreSQL 16) жасалды.

| Тексеру | Нәтиже |
| --- | --- |
| Көшірме | `campusservice-20261205T213202Z.dump` (cron `campusservice-db-backup`, `backup: ok`) |
| `restore_check` | `ok` |
| Кестелер / жолдар | 32 / 584 |
| Айырмашылықтар | `{}` |
| `restore_seconds` | 3,04 с |

**CI, `ca9695a`.** «Docker Compose және деректердің сақталуы» job-ының журналынан үзінді (жолдар қысқартылды, жергілікті жол алынып тасталды):

```text
{"backup": "ok", "dump": "campusservice-20261206T150731Z.dump", "size_bytes": 135208, ...}
== 3. Бөлек бос дерекқор: campusservice_restore_check
{"restore_check": "ok", "dump": "campusservice-20261206T150731Z.dump", "tables_checked": 36, "rows_checked": 550, ...}
OK: көшірме бөлек дерекқорға қалпына келтірілді, деректер манифестпен сәйкес.
```

Render нәтижесінің скриншоты (`04-restore-check-render.png`) жоқ. Нәтиже PR #67-дегі мәтін бойынша келтірілді.

## 5. Дедлайн еске салғышы: «Шығыс хаттар»

Production-дағы `/admin/` → «Шығыс хаттар» бетіне қолжетімділік жоқ (production аккаунты берілмеген), сондықтан бұл бөлім толтырылмады. [protocol-7.1.md](protocol-7.1.md), 4-бөлім өзгерген жоқ.

## Жетіспейтін скриншоттар (жоба иесі қосады)

Файлдарды осы бетке `docs/release/evidence/` қалтасына қосыңыз. Email, URL-дегі токендер, `DATABASE_URL`, кілттер мен Shell-дегі хост атаулары жасырылуы керек.

| Файл | Қайда ашу | Не көрінуі керек |
| --- | --- | --- |
| `01-ci-green.png` | GitHub → Actions → run 47664839889 | Екі job те жасыл, коммит `ca9695a` |
| `02-render-live.png` | Render → `campusservice` → Events | `ca9695a` — Deploy live, `Blueprint managed` |
| `03-ticket-photo-production.png` | https://campusservice.onrender.com → тестілік өтінім → фото жүктеу | Production-дағы карточка фотомен |
| `04-restore-check-render.png` | Render → `campusservice` → Shell (PR #67-дегі команда) | `"restore_check": "ok"`, кестелер, жолдар, `{}` |
| `05-outbox-reminder.png` | `/admin/` → «Шығыс хаттар» | Еске салғыш хаты: «Жіберілді», жіберу уақыты; алушы жасырылған |
