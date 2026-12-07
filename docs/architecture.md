# CampusService архитектурасы

Күйі: `main` `0bce8bd` бойынша (PR #74 «Мансап» аудармасы біріктірілгеннен кейін) + осы тармақтағы «Кітапхана» толтыру, тақырып/тіл сүзгілері және «Сақталғандар» (CR-05, 1-кеңейту), 07.12.2026. Мұнда тек кодта, [`render.yaml`](../render.yaml) пен [CI](../.github/workflows/ci.yml) ішінде бар нәрсе сипатталған.

## Жалпы сурет

```mermaid
flowchart LR
  Dev["PR → main"] --> GA
  subgraph GH["GitHub"]
    GA["GitHub Actions (ci.yml)<br/>Django тесттері (PostgreSQL)<br/>Docker Compose + restore_drill"]
  end
  GA -->|"checks pass → autoDeployTrigger: checksPass"| W
  U["Браузер<br/>(телефон, ноутбук)"] -->|HTTPS| W
  subgraph Render["Render Blueprint (render.yaml), Frankfurt"]
    W["Web: campusservice<br/>Docker, Django + gunicorn<br/>+ outbox ағыны<br/>preDeploy: migrate, translate_news"]
    C["Cron: campusservice-db-backup<br/>02:30 Asia/Almaty"]
    DB[("PostgreSQL 16<br/>campusservice-db<br/>(өтінімдер, жаңалықтар,<br/>мансап, кітапхана)")]
  end
  W --> DB
  C --> DB
  C -->|"pg_dump + манифест"| B1[("Cloudflare R2<br/>көшірмелер bucket")]
  W -.->|"restore_check (оқу кілті)"| B1
  W -->|"avatars/, ticket-photos/"| B2[("Cloudflare R2<br/>жабық bucket")]
  W -->|"SMTP 587 / 465"| M["Пошта провайдері"]
  W -.->|"BAGDAR_LLM_* берілсе"| L["LLM API<br/>(«Бағдар», ADR-0005)"]
  W -.->|"GEMINI_API_KEY берілсе:<br/>жариялау не өңдеу кезінде"| T["Gemini API<br/>жаңалық + «Мансап»<br/>карточкаларының аудармасы"]
```

Тұтас сызық — әрқашан қолданылатын байланыс. Үзік сызық — баптауға байланысты не қолмен іске қосылатын байланыс.

## Сұраудан deploy-ға дейін

1. PR → GitHub Actions: екі job ([ci.yml](../.github/workflows/ci.yml)).
2. `main`-ға merge → CI сәтті болса, Render Blueprint web service-ті шығарады (`autoDeployTrigger: checksPass`).
3. Жаңа нұсқа іске қосылар алдында `preDeployCommand: docker/predeploy.sh` орындалады: `migrate`, содан кейін `translate_news`. Аударма сәтсіз болса, deploy тоқтамайды, жаңалықтар түпнұсқа мәтінмен шығады.
4. Пайдаланушы HTTPS арқылы кіреді. Сайт деректерді PostgreSQL-ден оқиды, файлдарды R2-ден Django арқылы береді, хаттарды outbox арқылы SMTP-ге жібереді.

## Қосымшалар (`src/`)

| Қосымша | Жауапкершілігі | Негізгі ереже |
| --- | --- | --- |
| `config` | Баптаулар, URL | Production баптаулары тек орта айнымалыларынан |
| `core` | Басты бет, `/health/`, тіл, көшірме (`backup_db`, `restore_check`) | [ADR-0003](adr/0003-render-hosting.md) |
| `accounts` | Тіркелу, кіру (шектеумен), рөлдер, профиль, аватар, аккаунттарды басқару, аудит | Рөл тек `accounts.services.set_role`; бұғаттау/жабу тек `accounts.lifecycle` |
| `campus` | Корпус → қабат → аудитория → жұмыс орны, жабдық, ақау түрлері, аудитория паспорты мен QR, жұмыс күнтізбесі (CS-16) | Паспортта өтінімдер бойынша тек жалпы сан |
| `tickets` | Өтінім, мәртебелер, тарих, түсініктемелер, хабарламалар, есеп, өтінім фотосы (CS-15), тағайындау мерзімі (CS-16) | Мәртебе мен жауапты тек `tickets.services` (403 / 422) |
| `mailer` | Email outbox: кезек, қайталау (≤ 3), журнал, көшірмеден қорғау | Хат өзгеріспен бір транзакцияда кезекке қойылады ([ADR-0004](adr/0004-email-outbox.md)) |
| `deadlines` | Жеке дедлайндар және email еске салғыш | Тек иесіне; ауыстырылса ескі еске салғыш болдырылмайды |
| `community` | Студенттер чаты, шағым, модерация, достар | Email көрсетілмейді; никнейм не аты-жөні |
| `careers` | «Мансап» (CR-04): практика мен вакансия карточкалары, әкімші қолмен қосады; өтінім жұмыс берушінің сайтында; карточка мәтінінің kk/ru/en аудармасы (`translate_careers`) | Басқару тек `careers.services` (әкімші); студентке тек жарияланған әрі мерзімі өтпеген карточка (Asia/Almaty) |
| `library` | «Кітапхана» (CR-05): кітаптар мен оқу ресурстарының каталогы, атауы/авторы бойынша іздеу, тақырып пен материал тілі бойынша сүзгі, беттеу, оқуға сілтеме, «Сақталғандар» (`SavedItem`), CSV импорт (`import_library`) | Басқару тек `library.services` (әкімші); студент пен оқытушыға тек жарияланған жазба; сілтеме тек `https://` |
| `news` | Кампус жаңалықтары (CR-02): жариялау, басты бет пен кабинетте көрсету, kk/ru/en аудармасы (`translate_news`) | Аударма сәтсіз болса, түпнұсқа мәтін көрсетіледі |
| `bagdar` | «Бағдар» көмекшісі: кеңестер, өтінім мәртебесі (тек оқу), модель бапталса — жауап | Өтінім деректері модельге жіберілмейді ([ADR-0005](adr/0005-bagdar-assistant.md)) |

## Автоматты аударма (жаңалықтар және «Мансап»)

Екі модуль бір Gemini клиентін қолданады: [`core/gemini.py`](../src/core/gemini.py). Аударма тек әкімші жариялағанда не жарияланған мәтінді өңдегенде жасалады және PostgreSQL-ге JSON өрісі ретінде сақталады. Студент бетті ашқанда не тілді ауыстырғанда Gemini-ге сұрау жіберілмейді: шаблон сақталған мәтінді оқиды.

```mermaid
flowchart LR
  A["Әкімші: жариялау / өңдеу"] --> SV["news.services.save_item<br/>careers.services.save_offer"]
  SV -->|"түпнұсқа өзгерсе:<br/>translations = {}"| DB[("PostgreSQL<br/>news_newsitem.translations<br/>careers_careeroffer.translations")]
  SV --> TR["news.translation.translate_item<br/>careers.translation.translate_offer"]
  TR -->|"core.gemini.translate_fields<br/>(12 с, кілт тақырыпта)"| G["Gemini API"]
  G -->|"JSON: ru/en/kk"| TR
  TR -->|"мәтін әлі сол болса ғана<br/>UPDATE … translations"| DB
  TR -.->|"қате / кілт жоқ"| F["Ескерту әкімшіге;<br/>карточка түпнұсқамен көрінеді"]
  BF["manage.py translate_news<br/>manage.py translate_careers"] --> TR
  U["Студент: KK / RU / EN"] -->|"тек оқу, Gemini-сіз"| DB
```

| Модуль | Аударылатын өрістер | Өзгермейтін өрістер | Backfill |
| --- | --- | --- | --- |
| `news` (CR-03) | атауы, мәтіні, өтетін орны | күні мен уақыты | `translate_news` — `preDeployCommand` іске қосады |
| `careers` (CR-04, 1-кеңейту) | лауазым, қысқаша сипаттама, қала не жұмыс форматы | компания, мерзім, дереккөз сілтемесі | `translate_careers` — қолмен (Render Shell), `--dry-run` бар |

## Рөлдерді тексеру («Мансап» және «Кітапхана»)

Екі модуль бірдей үлгімен жасалған: бет рөлін декоратор тексереді, ал жазбаны өзгерту қайтадан сервис қабатында тексеріледі. Сондықтан тікелей POST сұрауы да, басқа коддан шақыру да әкімшісіз өзгеріс жасай алмайды.

```mermaid
flowchart TD
  R["HTTP сұрау"] --> D{"role_required(...)<br/>accounts.permissions"}
  D -->|"кірмеген"| L["302 → кіру беті"]
  D -->|"рөл сәйкес емес"| F["403"]
  D -->|"рөл сәйкес"| V["View (careers.views / library.views)"]
  V -->|"оқу: каталог, тізім"| Q["services.visible_offers / services.catalog<br/>тек status = published<br/>(мансап: мерзімі өтпеген)"]
  V -->|"жасау, өңдеу, жариялау, алу"| S{"services.require_manager<br/>get_role(user) == admin"}
  S -->|"жоқ"| F
  S -->|"иә"| W["save_* / set_published<br/>transaction + select_for_update<br/>(кітапхана: https:// тексеру)"]
  Q --> DB[("PostgreSQL<br/>careers_careeroffer<br/>library_libraryitem")]
  W --> DB
```

| Бет | Кім ашады | Не көрінеді |
| --- | --- | --- |
| `/careers/` | студент, әкімші | жарияланған, мерзімі өтпеген карточкалар |
| `/library/` | студент, оқытушы, әкімші | тек жарияланған жазбалар |
| `/library/saved/`, `/library/<id>/save/`, `/library/<id>/unsave/` | студент, оқытушы, әкімші | тек өз тізімі (`SavedItem.user = request.user`) және тек жарияланған жазбалар; сақтау тек POST |
| `/careers/manage/…`, `/library/manage/…` | тек әкімші | барлық жазбалар, жобалар мен жариялаудан алынғандарды қоса |

IT маманы бұл беттерге 403 алады, мәзірде пункттер көрсетілмейді.

## Деректер мен сыртқы қызметтер

| Не | Қайда | Баптау (тек орта айнымалылары) |
| --- | --- | --- |
| Негізгі деректер | Render PostgreSQL 16 (`0.1c-256mb`, 1 GB) | `DATABASE_URL` (Render береді) |
| Күнделікті көшірме | Cloudflare R2, 30 күн. 06.12.2026 Render-де бөлек дерекқорға қалпына келтірілді: `restore_check: ok`, 32 кесте, 584 жол, айырмашылық жоқ, 3,04 с ([ADR-0003](adr/0003-render-hosting.md), PR #67 біріктірілген; [скриншот](release/evidence.md#4-көшірмеден-қалпына-келтіру-restore_check)) | `BACKUP_S3_*` |
| Аватарлар | Бөлек R2 bucket, жабық; сайт арқылы тек кірген пайдаланушыларға | `AVATAR_S3_*` |
| Өтінім фотолары (CS-15) | Аватарлармен бір жабық R2 bucket, `ticket-photos/` префиксі. Фото тек `requests/<id>/photo/` арқылы беріледі, алдымен өтінімге қол жеткізу құқығы тексеріледі. Production-да 06.12.2026 тексерілді: өтінім №7 ([скриншот](release/evidence.md#3-тестілік-өтінімнің-карточкасы-фотомен-cs-15)) | `AVATAR_S3_*`, `TICKET_PHOTO_S3_PREFIX` |
| «Мансап» карточкалары, «Кітапхана» жазбалары | Сол PostgreSQL: `careers_careeroffer`, `library_libraryitem` кестелері (миграциялар `careers.0001_initial`, `library.0001_initial`, deploy кезінде `preDeployCommand` орындайды). Файл сақталмайды, R2 қолданылмайды; сыртқы дереккөзге тек сілтеме | Жаңа айнымалы жоқ |
| «Кітапхана» каталогы мен «Сақталғандар» (CR-05, 1-кеңейту) | Сол PostgreSQL: `library_libraryitem` (жаңа өрістер `topic`, `language`, `source`) және `library_saveditem` (бірегей `user + item`), миграция `library.0002_catalog_topics_saved`. Бастапқы толтыру — репозиторийдегі [`catalog.csv`](../src/library/data/catalog.csv), `manage.py import_library` иесі Render Shell-де қолмен іске қосады (`preDeployCommand`-қа қосылмаған) | Жаңа айнымалы жоқ |
| Жаңалық және «Мансап» аудармасы | Gemini API (`core/gemini.py`). Нәтиже PostgreSQL-де: `news_newsitem.translations`, `careers_careeroffer.translations`. Backfill: `translate_news` (deploy кезінде), `translate_careers` (қолмен) | `GEMINI_API_KEY` |
| Email | SMTP (587 STARTTLS не 465 SSL) | `EMAIL_*`, `DEFAULT_FROM_EMAIL`, `IT_DUTY_EMAIL` |
| «Бағдар» моделі | OpenAI-үйлесімді API. Production-да модель бапталғаны бөлек расталмаған: `BAGDAR_LLM_*` мәндерін Render Environment-те тексеру керек; бос болса — модельсіз режим (кеңестер + өтінім мәртебесі) | `BAGDAR_LLM_*` |

Құпиялар репозиторийде жоқ: `render.yaml`-да олар `sync: false`, мәндерін жоба иесі Render Dashboard-та енгізеді.

## Сапа және жеткізу

- **CI** ([ci.yml](../.github/workflows/ci.yml)), әр PR мен `main`-ға push-та:
  - «Django тесттері (PostgreSQL)»: аударма каталогтары, `check`, миграциялар, `collectstatic`, барлық тесттер (S3 эмуляторы `moto`-мен);
  - «Docker Compose және деректердің сақталуы»: образ, қайта іске қосудан кейін деректер сақталуы, көшірмеден қалпына келтіру жаттығуы, контейнердегі тесттер.
- **Deploy:** Render Blueprint ([render.yaml](../render.yaml)) `main`-ды CI сәтті өткенде ғана шығарады (`autoDeployTrigger: checksPass`). Миграциялар мен аударма `preDeployCommand: docker/predeploy.sh` арқылы орындалады.
- **Шығарылым дәлелі:** [docs/release/protocol-7.1.md](release/protocol-7.1.md), скриншоттар: [docs/release/evidence.md](release/evidence.md).
