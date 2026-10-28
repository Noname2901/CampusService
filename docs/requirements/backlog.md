# CampusService backlog

Жаңартылған күні: 02.10.2026. [Project Board](https://github.com/users/Noname2901/projects/1/views/1).

18 User Story: 14 MVP және 4 R2. CS-xx — тұрақты талап идентификаторы, ал #N — GitHub issue нөмірі. Бағалар алдын ала; орындалған нақты уақыт емес.

| ID / GitHub Issue | Атауы | Epic | Size | Сағат | Релиз |
| --- | --- | --- | --- | ---: | --- |
| [CS-01 / #4](https://github.com/Noname2901/CampusService/issues/4) | Жүйеге кіру | access | S | 4 | MVP |
| [CS-02 / #7](https://github.com/Noname2901/CampusService/issues/7) | Рөлді тағайындау | access | S | 3 | MVP |
| [CS-03 / #8](https://github.com/Noname2901/CampusService/issues/8) | Анықтамалықтарды жүргізу | intake | S | 3 | MVP |
| [CS-04 / #5](https://github.com/Noname2901/CampusService/issues/5) | Техникалық өтінім беру | intake | M | 5 | MVP |
| [CS-05 / #23](https://github.com/Noname2901/CampusService/issues/23) | Өтінімдер кезегін көру | dispatch | S | 3 | MVP |
| [CS-06 / #9](https://github.com/Noname2901/CampusService/issues/9) | Жауапты маманды бекіту | dispatch | S | 3 | MVP |
| [CS-07 / #24](https://github.com/Noname2901/CampusService/issues/24) | Кезекті сүзу | dispatch | S | 2 | MVP |
| [CS-08 / #6](https://github.com/Noname2901/CampusService/issues/6) | Өтінім мәртебесін өзгерту | resolution | M | 5 | MVP |
| [CS-09 / #10](https://github.com/Noname2901/CampusService/issues/10) | Өтінімге түсініктеме қосу | resolution | S | 3 | MVP |
| [CS-10 / #11](https://github.com/Noname2901/CampusService/issues/11) | Мәртебе тарихын көру | resolution | S | 3 | MVP |
| [CS-11 / #25](https://github.com/Noname2901/CampusService/issues/25) | Өз өтінімдерін бақылау | control | S | 3 | MVP |
| [CS-12 / #12](https://github.com/Noname2901/CampusService/issues/12) | Өтінім мәртебесі туралы хабарлама алу | control | S | 3 | MVP |
| [CS-13 / #26](https://github.com/Noname2901/CampusService/issues/26) | Өтінімнің шешілуін растау немесе қайтару | control | S | 3 | MVP |
| [CS-14 / #14](https://github.com/Noname2901/CampusService/issues/14) | Негізгі есепті қарау | control | M | 4 | MVP |
| [CS-15 / #27](https://github.com/Noname2901/CampusService/issues/27) | Өтінімге фотосурет тіркеу | intake | M | 5 | R2 |
| [CS-16 / #28](https://github.com/Noname2901/CampusService/issues/28) | Тағайындалмай кешіккен өтінімдерді белгілеу | dispatch | S | 3 | R2 |
| [CS-17 / #29](https://github.com/Noname2901/CampusService/issues/29) | Есепті CSV форматына экспорттау | control | S | 3 | R2 |
| [CS-18 / #30](https://github.com/Noname2901/CampusService/issues/30) | Email арқылы хабарлама алу | control | M | 5 | R2 |

**MVP: 47 сағат; R2: 16 сағат; барлығы: 63 сағат.** НФТ, интеграция, инфрақұрылым, миграция, оқыту және толық қабылдау жұмысы ЛЗ5 WBS-де бөлек есептеледі. Бұл сома ЛЗ3 қаржылық моделіндегі барлық әзірлеу еңбегін алмастырмайды.

Толық мәтіндер мен критерийлер [issues/](issues/) папкасында және тиісті GitHub Issue сипаттамасында. Репозиторий көшірмелері осы жаңартуда трекердегі нақтыланған талаптарға сәйкестендірілді.

## Labels және жоспарлау

Әр User Story-де type:user-story, epic:<атауы>, release:mvp/r2, size:s/m, priority:high/medium меткалары бар. MVP — High, R2 — Medium. Қазіргі талаптар Backlog-та. Келісілгені Ready-ге көшеді; іске асыру басталғанда In Progress болады.

Iteration және Target date ЛЗ5-та нақты capacity мен тәуелділіктер бойынша жоспарланады. Бұрын қойылған даталар жаңа бекітілген релиз жоспарын білдірмейді.

## Ескі үлкен тапсырма

[#13 — Есептілік және экспорт](https://github.com/Noname2901/CampusService/issues/13) ата-ана карточкаға айналдырылды: [CS-14 / #14](https://github.com/Noname2901/CampusService/issues/14) — MVP, M, 4 сағат; [CS-17 / #29](https://github.com/Noname2901/CampusService/issues/29) — R2, S, 3 сағат. Ата-ананың бұрынғы L және 6 сағат бағасы алынып тасталды. Жалпы еңбек көлеміне жеке қосылмайды.

Scope, ADR, талаптарды нақтылау және MVP тестілеу сияқты task-тар 18 User Story санына кірмейді. [ЛЗ2 байланысы](lz2-traceability.md).

## Талаптардың күйі

Issue-лерді енгізу бағдарламаның дайын екенін немесе тесттердің өткенін білдірмейді. Сұхбат жауаптары әзірше жоқ. CS-13 шешімді растау тәртібі, CS-16 жұмыс күнтізбесі, CS-18 email арнасы және NFR-09 дерек сақтау мерзімі жауапты тараппен келісіледі.

## ЛЗ7 — қауіпсіздік шаралары

| ID | Тапсырма | Қабылдау шарты | Жауапты | Мерзімі | Байланысты тәуекел |
|---|---|---|---|---|---|
| SEC-01 | Өтініштерге қолжетімділікті сервер жағында тексеру | Бір пайдаланушы басқа пайдаланушының өтінішін көре немесе өзгерте алмайды; теріс тест орындалған. | Ауезханов Нурсейит | 04.11.2026 | R-01, R-11 |
| SEC-02 | Trivy және Gitleaks арқылы репозиторийді тексеру | Екі сканның нақты командалары мен нәтижелері жазылған; табылған мәселелер RAID-журналға тіркелген. | Ауезханов Нурсейит | 06.11.2026 | R-09, R-10 |
| SEC-03 | Қолжетімділік пен деректерді сақтау тәртібін құжаттау | Рөлдер, сақталатын деректер, сақтау орны мен мерзімі тексерілген; белгісіз тұстар расталғанша ашық деп көрсетілген. | Ауезханов Нурсейит | 08.11.2026 | R-02, R-18 |

**Ескерту:** бұл — жоспарланған жұмыстар; орындалғаны тек нақты тексерілгеннен кейін белгіленеді.
