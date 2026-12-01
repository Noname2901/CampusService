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
- **1-кезең — сайт негізі** ([product-plan.md, 7](docs/product-plan.md#7-әзірлеу-кезеңдері)):
  - Django 5.2 және PostgreSQL 16, Docker Compose арқылы іске қосу;
  - деректер атаулы томда сақталады;
  - интерфейс тілдері kk (әдепкі), ru, en; тіл ауыстырғыш;
  - адаптивті басты бет, батырма басу анимациясы;
  - `/health/` — сервис пен дерекқордың күйі;
  - автоматты тесттер (`tests/`) және GitHub Actions CI (`.github/workflows/ci.yml`).
- **2-кезең — тіркеу, рөлдер, анықтамалықтар:**
  - тіркелу, кіру, шығу; құпиясөздер Argon2id хэшімен (NFR-06);
  - 4 рөл: тіркелген пайдаланушы әрқашан **студент**; оқытушы, IT маманы және әкімші рөлдерін тек **әкімші** береді (сервер тексереді, әр өзгеріс аудитке жазылады — NFR-07);
  - кіру және тіркелу беті kk/ru/en: қою көк фондағы бөлшектерден тұратын ми силуэті, курсор немесе саусақ жанында нүктелер жиналып сызықтармен жалғанады; `prefers-reduced-motion` кезінде статикалық силуэт;
  - «Нұр» анықтамалықтары: әр түрлі қабатты 7 корпус, 28 аудитория (дәрісхана, семинар бөлмесі, компьютерлік сынып, зертхана), жеке жұмыс орындары, жабдық, 6 ақау санаты;
  - «корпус → қабат → аудитория» таңдауы; әкімші анықтамалықтарды «Анықтамалықтар» бөлімінде басқарады;
  - 4 рөлдің құқықтар матрицасының тесттері.

### Әзірге жоқ

- Өтінімдер және олардың циклі (3-кезең).
- Тұрақты серверге орналастыру және HTTPS (4-кезең).

### Жоспарланғаны

1. **v0.1 — бірінші жұмыс шығарылымы:** Django, PostgreSQL, тіркеу, рөлдер және өтінімнің толық циклі.
2. **Шығарылым критерийі:** тұрақты жалпыға ашық HTTPS сілтемесі, production-дағы PostgreSQL, әзірлеушінің ноутбугы өшірулі кезде өтінімнің толық циклі екі құрылғыдан өтеді ([product-plan.md, 7.1](docs/product-plan.md#71-шығарылым-критерийі-4-кезең)).
3. **Кеңейтулер:**
   - QR коды бар аудитория паспорты;
   - email-еске салғышы бар жеке дедлайндар;
   - барлық тіркелген студенттерге ашық ортақ чат (авторының аты мен тегі көрінеді) және профильдегі достыққа сұраулар;
   - «Бағдар» — өтінім мәтіні бойынша санат ұсыну; ЛЗ-12 бойынша кілт сөздер ережелерімен салыстырып бағалау жоспарланған, замерлер әлі жүргізілмеген ([bagdar-lz12-plan.md](docs/ai/bagdar-lz12-plan.md)).

**Тілдер (NFR-10):** әдепкі тіл — қазақ тілі. Алты негізгі экран — кіру, өтінім беру, кезек, өтінім карточкасы, хабарлама, есеп — басқару элементтері мен қате мәтіндерін қоса kk, ru, en тілдерінде болады.

Интерфейс адаптивті; кіру бетінде бөлшектерден тұратын интерактивті ми силуэті болады.

## Жергілікті іске қосу

Қажет: Docker және Docker Compose. Командалар репозиторий түбірінен орындалады.

```bash
cp .env.example .env
```

```bash
docker compose up -d --build --wait
```

Сайт: http://localhost:8000 (әдепкі тіл — қазақ тілі, жоғарғы оң жақта KK / RU / EN).

Тоқтату (деректер сақталады):

```bash
docker compose down
```

`docker compose down -v` командасы дерекқор томын **жояды** — тексеру кезінде оны қолданбаңыз.

### Тексеруді қайталау

Барлық тексеруді бір скрипт орындайды: іске қосу, `/health/`, миграциялар, тест жазбасын жасау, контейнерлерді жойып қайта қосу және жазбаның сақталғанын тексеру. Соңында `OK` шығуы керек.

```bash
./scripts/check_persistence.sh
```

Сол тексеру қолмен, қадам бойынша:

1. Сервис пен дерекқордың күйі — `{"status": "ok", "database": "postgresql"}` күтіледі:

   ```bash
   curl http://localhost:8000/health/
   ```

2. Барлық миграция PostgreSQL-де қолданылған — команда қатесіз аяқталады, `showmigrations` тізімінде барлық жол `[X]`:

   ```bash
   docker compose exec web python manage.py migrate --check
   ```

   ```bash
   docker compose exec web python manage.py showmigrations
   ```

   ```bash
   docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\dt"'
   ```

3. Тест жазбасын жасау (зиянсыз пайдаланушы тобы):

   ```bash
   docker compose exec web python manage.py shell -c "from django.contrib.auth.models import Group; print(Group.objects.get_or_create(name='persistence-check'))"
   ```

4. Контейнерлерді жойып, қайта іске қосу:

   ```bash
   docker compose down
   ```

   ```bash
   docker compose up -d --wait
   ```

5. Жазба сақталды — `True` күтіледі:

   ```bash
   docker compose exec web python manage.py shell -c "from django.contrib.auth.models import Group; print(Group.objects.filter(name='persistence-check').exists())"
   ```

6. Тілдер: бірінші сұрау қазақ тілінде, браузер тілі орысша болса да; cookie арқылы таңдалған тіл қолданылады:

   ```bash
   curl -s -H "Accept-Language: ru" http://localhost:8000/ | grep -o '<html lang="[a-z]*">'
   ```

   ```bash
   curl -s -b "django_language=ru" http://localhost:8000/ | grep -o '<h1[^<]*</h1>'
   ```

7. Автоматты тесттер (контейнер ішінде, PostgreSQL-де):

   ```bash
   docker compose exec web python manage.py test tests
   ```

### Рөлдер және тест аккаунттары

Тіркелген әр пайдаланушы — студент. Бірінші әкімшіні сервердің командалық жолынан тағайындаңыз (алдымен сайтта тіркеліңіз):

```bash
docker compose exec web python manage.py set_role you@example.com admin
```

Кейін әкімші рөлдерді «Пайдаланушылар және рөлдер» бетінде береді.

Әр рөлге бір тест аккаунты (`student@`, `teacher@`, `it@`, `admin@nur.example`). Құпиясөзді өзіңіз беріңіз — ол репозиторийде сақталмайды:

```bash
docker compose exec web python manage.py create_demo_users --password 'өз-құпиясөзіңіз'
```

### 2-кезеңді тексеру

1. http://localhost:8000/accounts/register/ — тіркелгеннен кейін жеке кабинетте «Студент» белгісі шығады.
2. `admin@nur.example` аккаунтымен кіріп, «Пайдаланушылар және рөлдер» бетінде жаңа пайдаланушыға «Оқытушы» рөлін беріңіз; ол келесі бетті ашқанда жаңа рөлді көреді.
3. Студент, оқытушы немесе IT маманы ретінде http://localhost:8000/accounts/users/ ашылмайды (403), ал http://localhost:8000/admin/ кіру бетіне жібереді.
4. «Аудиториялар»: C корпусы → 1-қабат → C-101 — 16 жұмыс орны бар компьютерлік сынып; A → 1-қабат → A-101 — компьютері жоқ дәрісхана.
5. Кіру бетін телефоннан немесе браузердің мобильді режимінде ашыңыз; жүйеде «қозғалысты азайту» қосулы болса, ми силуэті қозғалмайды.

### Аудармалар

Мәтіндер `src/locale/{kk,ru,en}/LC_MESSAGES/django.po` файлдарында, аудармалар — `scripts/translations.py`. Компиляцияланған `.mo` файлдары репозиторийде сақталады, сондықтан образға gettext қажет емес. Мәтін қосылса немесе өзгерсе (gettext орнатылған болуы керек):

```bash
cd src && python ../manage.py makemessages -l kk -l ru -l en --no-obsolete --no-location
```

```bash
python scripts/translations.py
```

```bash
cd src && python ../manage.py compilemessages
```

`scripts/translations.py` аудармасы жоқ мәтін болса, қатемен тоқтайды.

## Құжаттар

| Тақырып | Файл |
| --- | --- |
| Өнім жоспары және кезеңдер | [docs/product-plan.md](docs/product-plan.md) |
| «Бағдар» ЛЗ-12 бағалау жоспары | [docs/ai/bagdar-lz12-plan.md](docs/ai/bagdar-lz12-plan.md) |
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
