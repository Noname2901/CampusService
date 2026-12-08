# ЛЗ 10. CI/CD пайплайны және DORA дашборды

**Қорғайтын және жүктейтін:** Нурсейит. **Команда:** Нурсейит — PM / Team Lead + Developer; Нұрлыбек — Business Analyst + QA / Documentation.

Барлық сан мен файл — осы репозиторийден. Толық есеп пен тексеру: [docs/labs/README.md](../README.md), үлес кестесі: [team-contributions.md](../team-contributions.md).

## 1. Тапсырма (методичка бойынша)

Жұмыс істейтін пайплайн, төрт DORA метрикасының дашборды, rollback чек-листі бар релиз жоспары.

## 2. Қысқаша теория

- CI — әр өзгерісте автоматты тексеру; CD — тексерілген нұсқаны автоматты шығару.
- DORA: Deployment frequency (deploy жиілігі), Lead time for changes (өзгерістен production-ға дейін), Change failure rate (сәтсіз deploy үлесі), MTTR (қалпына келу уақыты).
- Метриканы өз деректерімізден есептейміз; деректер болмаса — N/D деп жазамыз, ойдан сан шығармаймыз.
- Rollback — сәтсіз релизде алдыңғы нұсқаға қайту жоспары.

## 3. Не жасалды

- GitHub Actions CI: аудармалар, manage.py check, миграция, collectstatic, **610 тест** PostgreSQL-де, DORA тексеруі, Docker Compose және restore_drill.
- Render: autoDeployTrigger: checksPass — CI сәтті болса ғана deploy; predeploy-да миграция, /health/ тексеруі.
- DORA (02–03.12.2026): **5,5 deploy/күн** (11 SHA), lead time медианасы **3,5 мин**; CFR және MTTR — N/D.
- Релиз жоспары және rollback чек-листі; PR #49.

## 4. Скриншоттар және графиктер

**CI/CD схемасы: PR → тесттер → Render deploy**

![CI/CD схемасы: PR → тесттер → Render deploy](img/CI_CD.svg)

**/health/ — deploy кейінгі тексеру**

![/health/ — deploy кейінгі тексеру](img/12_Health.jpg)

**Production-дағы /health/**

![Production-дағы /health/](../../../docs/release/evidence/02-health-production.jpg)

_Сайт скриншоттары — жергілікті стенд, демо деректер (08.12.2026)._

## 5. Кім не істеді

| Нурсейит | Нұрлыбек | Дәлел |
| --- | --- | --- |
| CI/CD, Render deploy, DORA (ИИ-көмекшімен) | Тест нәтижелерін және backup/restore хаттамасын қарау | [PR #49](https://github.com/Noname2901/CampusService/pull/49) |

Команданың бағасы: екі қатысушының да үлесі көп. Нұрлыбектің бағанын ол өзі растап, өз аккаунтынан енгізген (PR #78).

## 6. Қорғауда не ашып көрсету

- [`.github/workflows/ci.yml`](../../../.github/workflows/ci.yml)
- <https://github.com/Noname2901/CampusService/actions>
- [`docs/dora/dashboard.md`](../../../docs/dora/dashboard.md), [`scripts/dora_metrics.py`](../../../scripts/dora_metrics.py)
- [`render.yaml`](../../../render.yaml)
- [`docs/release/rollback-checklist.md`](../../../docs/release/rollback-checklist.md)

## 7. Мүмкін сұрақтар

**С:** CFR неге N/D?  
**Ж:** Инцидент журналы жүргізілмеген. Дерек жоқ санды ойдан шығармадық.

**С:** main қорғалған ба?  
**Ж:** Жоқ: тегін жабық репозиторийде мүмкін емес (API 403). Орнына Render тек CI сәтті болғанда deploy жасайды.

**С:** Lead time қалай есептелді?  
**Ж:** PR merge уақыты мен сол коммиттің Render-дегі бірінші Live уақыты арасы; 10 коммиттің медианасы.

## 8. Олқылықтар — ашық айтамыз

- CFR, MTTR — N/D.
- PR #40, #41, #45 deploy-лары CI аяқталмай басталған.
- CI-да линтер жоқ.
