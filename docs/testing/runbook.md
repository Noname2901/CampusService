# CampusService runbook (ЛЗ11)

Күйі: 03.12.2026, `main` `08814fd`. Кезекші не істейтінін қысқа көрсетеді. Барлық өзгерісті (Render, `main`, құпиялар) тек **жоба иесі** жасайды; басқалар бақылап, инцидент журналына жазады және иесіне хабарлайды.

## 1. Жүйе картасы

| Компонент | Қайда | Тексеру |
| --- | --- | --- |
| Web (`campusservice`) | Render, Frankfurt, Docker, `0.5c-512mb`, 2 gunicorn worker | `https://campusservice.onrender.com/health/` |
| Дерекқор (`campusservice-db`) | Render PostgreSQL 16, `0.1c-256mb`, 1 GB | `/health/` ішіндегі `database` |
| Көшірме (`campusservice-db-backup`) | Render Cron, күн сайын 02:30 Asia/Almaty → R2 `campusservice-backups`, 30 күн | Render → Cron Job → Logs |
| Аватарлар | R2 `campusservice-avatars` (жабық) | Профильде аватар ашылады |
| Email | SMTP, `mailer` outbox (gunicorn ішіндегі ағын, `OUTBOX_WORKER=1`) | Django admin → «Шығыс хаттар» |
| «Бағдар» моделі | `BAGDAR_LLM_*` берілсе ғана | Бос болса — модельсіз режим (қалыпты) |

Архитектура: [docs/architecture.md](../architecture.md). Deploy: `main`-ға merge → CI жасыл → Render Auto-Deploy (`checksPass`), миграциялар `preDeployCommand`-та.

## 2. Күнделікті тексеру (2 минут)

1. `/health/` → `{"status": "ok", "database": "postgresql"}`, HTTP 200.
2. Render → `campusservice` → **Events**: соңғы deploy «Live».
3. Render → `campusservice-db-backup` → соңғы іске қосу сәтті (exit 0).
4. Django admin → «Шығыс хаттар»: `failed` күйіндегі жаңа хат жоқ.

> NFR-04 «әр 60 с health-check» — Render-дің ішкі `healthCheckPath` тексеруі ғана. Сыртқы uptime мониторы **бапталмаған**; қолжетімділіктің айлық пайызы есептелмейді.

## 3. Ақаулар және әрекеттер

### 3.1. Сайт ашылмайды не `/health/` 503

| Белгі | Ықтимал себебі | Әрекет |
| --- | --- | --- |
| `{"status": "error", "database": "unavailable"}` (503) | Дерекқор қолжетімсіз не толды | Render → `campusservice-db` → Status, Metrics (диск 1 GB). Render-дің өз ақауы болса — status.render.com |
| Render-де «Deploy failed», ескі нұсқа жұмыс істеп тұр | CI өтті, бірақ сборка не `migrate` құлады | Deploy логын қарау; түзету PR арқылы. Ескі нұсқа Live болып қалады |
| Соңғы deploy-дан кейін 5xx | Жаңа коммиттегі қате | [rollback-checklist.md](../release/rollback-checklist.md) |
| Бірінші сұраным баяу (бірнеше секунд), кейін қалыпты | Салқын старт | Әрекет қажет емес; қайталанса — Metrics |

### 3.2. Пайдаланушы кіре алмайды

| Белгі | Әрекет |
| --- | --- |
| «Сәтсіз әрекеттер тым көп…» | Кіру шектеуі (`LOGIN_THROTTLE`: бір аккаунт+IP — 5, аккаунт — 10, IP — 30 әрекет 15 минутта; бұғат 15 минут). 15 минут күту. Көп пайдаланушыда бір уақытта болса — бір NAT/IP артындағы шабуыл не қате `DJANGO_CLIENT_IP_HEADER` |
| Аккаунт бұғатталған не жабылған | Әкімші → «Пайдаланушылар және рөлдер»: күйі мен аудит жазбасы (`AccountAction`). Бұғатты тек әкімші алады |
| Құпиясөзін ұмытты | Әкімшіге хабарласу; құпиясөз чатқа не тикетке жазылмайды |

### 3.3. Хаттар келмейді

1. Django admin → «Шығыс хаттар»: хаттың күйі (`pending` / `sent` / `failed`), `attempts`, `last_error`.
2. `pending` және `attempts` өсуде → SMTP қолжетімсіз; провайдердің күйін тексеру. Outbox бірінші әрекеттен кейін 3 рет қайталайды (`MAX_ATTEMPTS = 4`), хат жоғалмайды.
3. `failed` → `last_error` бойынша себеп (аутентификация, мекенжай). `EMAIL_*` мәндерін тек жоба иесі Render Environment-те өзгертеді.
4. Ағын тоқтаған сияқты болса → Render Shell: `python manage.py send_outbox` (бір рет өңдейді).

### 3.4. Аватар көрінбейді

- R2 `AVATAR_S3_*` кілттері не bucket атауы өзгерген болуы мүмкін → Render Logs-та `botocore` қателері.
- Аватардың болмауы өтінім циклін бұзбайды: дәрежесі Low/Medium.

### 3.5. Көшірме сәтсіз

1. Cron Logs: `pg_dump` не R2 жүктеу қатесі.
2. `BACKUP_S3_*` кілттері мерзімі, bucket құқықтары.
3. Келесі түнге дейін түзетілмесе, RPO (24 сағ) бұзылады — инцидент ретінде тіркеу.
4. Қалпына келтіру тексеруі: [ADR-0003](../adr/0003-render-hosting.md) «restore_check»; жергілікті жаттығу — `./scripts/restore_drill.sh`.

### 3.6. Деректердің қате өзгеруі не бөтен өтінімнің көрінуі

**Critical.** Жоба иесіне бірден хабарлау, скриншот пен уақытты сақтау, [postmortem](postmortem-template.md) міндетті. Өтінім мәртебесін дерекқорда қолмен өзгертпеу: тарих (`TicketHistory`) өзгертілмейді.

### 3.7. «Бағдар» жауап бермейді

Модель API қолжетімсіз не лимит бітті → көмекші кеңестер мен өтінім мәртебесін бәрібір көрсетеді. Өтінім циклі бұзылмайды. `BAGDAR_LLM_*` мәндерін тек жоба иесі өзгертеді.

## 4. Инцидент барысы

1. **Анықтау:** белгі, басталу уақыты (Asia/Almaty) → [rollback-checklist](../release/rollback-checklist.md) «Инцидентті тіркеу» кестесі.
2. **Хабарлау:** жоба иесіне.
3. **Тұрақтандыру:** rollback не баптауды қайтару (иесі).
4. **Тексеру:** `/health/`, кіру, «Менің өтінімдерім», карточка.
5. **Postmortem:** Critical/High инцидентте 2 жұмыс күні ішінде, [үлгі](postmortem-template.md) бойынша.

## 5. Жүктеме тестін қайталау (тек тест стенді)

Production-ға жүктеме берілмейді. Стенд пен командалар: [load/load-test-report.md](load/load-test-report.md).
