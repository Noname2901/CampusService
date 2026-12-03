# CampusService архитектурасы

Күйі: `main` `0ffca10` бойынша, 03.12.2026. Мұнда тек кодта, [`render.yaml`](../render.yaml) пен [CI](../.github/workflows/ci.yml) ішінде бар нәрсе сипатталған.

## Жалпы сурет

```mermaid
flowchart LR
  U["Браузер<br/>(телефон, ноутбук)"] -->|HTTPS| W
  subgraph Render["Render, Frankfurt"]
    W["Web: campusservice<br/>Docker, Django + gunicorn<br/>+ outbox ағыны"]
    C["Cron: campusservice-db-backup<br/>02:30 Asia/Almaty"]
    DB[("PostgreSQL 16<br/>campusservice-db")]
  end
  W --> DB
  C --> DB
  C -->|pg_dump| B1[("Cloudflare R2<br/>көшірмелер bucket")]
  W -->|аватарлар| B2[("Cloudflare R2<br/>campusservice-avatars")]
  W -->|SMTP 587| M["Пошта провайдері"]
  W -.->|BAGDAR_LLM_* берілсе| L["LLM API<br/>(«Бағдар», ADR-0005)"]
```

## Қосымшалар (`src/`)

| Қосымша | Жауапкершілігі | Негізгі ереже |
| --- | --- | --- |
| `config` | Баптаулар, URL | Production баптаулары тек орта айнымалыларынан |
| `core` | Басты бет, `/health/`, тіл, көшірме (`backup_db`, `restore_check`) | [ADR-0003](adr/0003-render-hosting.md) |
| `accounts` | Тіркелу, кіру (шектеумен), рөлдер, профиль, аватар, аккаунттарды басқару, аудит | Рөл тек `accounts.services.set_role`; бұғаттау/жабу тек `accounts.lifecycle` |
| `campus` | Корпус → қабат → аудитория → жұмыс орны, жабдық, ақау түрлері, аудитория паспорты мен QR | Паспортта өтінімдер бойынша тек жалпы сан |
| `tickets` | Өтінім, мәртебелер, тарих, түсініктемелер, хабарламалар, есеп | Мәртебе мен жауапты тек `tickets.services` (403 / 422) |
| `mailer` | Email outbox: кезек, қайталау (≤ 3), журнал, көшірмеден қорғау | Хат өзгеріспен бір транзакцияда кезекке қойылады ([ADR-0004](adr/0004-email-outbox.md)) |
| `deadlines` | Жеке дедлайндар және email еске салғыш | Тек иесіне; ауыстырылса ескі еске салғыш болдырылмайды |
| `community` | Студенттер чаты, шағым, модерация, достар | Email көрсетілмейді; никнейм не аты-жөні |
| `bagdar` | «Бағдар» көмекшісі: кеңестер, өтінім мәртебесі (тек оқу), модель бапталса — жауап | Өтінім деректері модельге жіберілмейді ([ADR-0005](adr/0005-bagdar-assistant.md)) |

## Деректер мен сыртқы қызметтер

| Не | Қайда | Баптау (тек орта айнымалылары) |
| --- | --- | --- |
| Негізгі деректер | Render PostgreSQL 16 (`0.1c-256mb`, 1 GB) | `DATABASE_URL` (Render береді) |
| Күнделікті көшірме | Cloudflare R2, 30 күн | `BACKUP_S3_*` |
| Аватарлар | Бөлек R2 bucket, жабық; сайт арқылы тек кірген пайдаланушыларға | `AVATAR_S3_*` |
| Email | SMTP (587 STARTTLS не 465 SSL) | `EMAIL_*`, `DEFAULT_FROM_EMAIL`, `IT_DUTY_EMAIL` |
| «Бағдар» моделі | OpenAI-үйлесімді API. Production-да модель бапталғаны бөлек расталмаған: `BAGDAR_LLM_*` мәндерін Render Environment-те тексеру керек; бос болса — модельсіз режим (кеңестер + өтінім мәртебесі) | `BAGDAR_LLM_*` |

Құпиялар репозиторийде жоқ: `render.yaml`-да олар `sync: false`, мәндерін жоба иесі Render Dashboard-та енгізеді.

## Сапа және жеткізу

- **CI** ([ci.yml](../.github/workflows/ci.yml)), әр PR мен `main`-ға push-та:
  - «Django тесттері (PostgreSQL)»: аударма каталогтары, `check`, миграциялар, `collectstatic`, барлық тесттер (S3 эмуляторы `moto`-мен);
  - «Docker Compose және деректердің сақталуы»: образ, қайта іске қосудан кейін деректер сақталуы, көшірмеден қалпына келтіру жаттығуы, контейнердегі тесттер.
- **Deploy:** Render `main`-ды CI сәтті өткенде ғана шығарады (`autoDeployTrigger: checksPass`), миграциялар — `preDeployCommand`.
- **Шығарылым дәлелі:** [docs/release/protocol-7.1.md](release/protocol-7.1.md).
