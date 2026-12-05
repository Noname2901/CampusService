# CampusService статус-есебі: Sprint 2 (2026-10-21 — 2026-10-27)

- **Кезең:** 2026-10-21 00:00 — 2026-10-27 23:59 (UTC+05:00). Спринт күндері: ЛЗ9 метрикалар кестесі (иесінің архиві, metrics.xlsx, Summary: «14–27.10.2026») және docs/sprints/sprint_plan.md. Күндер қоса алынады, уақыт белдеуі UTC+5.
- **Дереккөз:** GitHub REST API, `Noname2901/CampusService`, сурет 2026-12-05T15:48:37+00:00 (UTC).
- **Сандарды кім есептеді:** `pm/status_report.py` (модель емес).

## Фактілер (скрипт)

| Көрсеткіш | Мәні | Тізім |
| --- | --- | --- |
| Жабылған issue | 0 | жоқ |
| Ашылған issue | 0 | жоқ |
| Кезең соңында ашық issue | 21 | [#3](https://github.com/Noname2901/CampusService/issues/3) Define MVP requirements, [#4](https://github.com/Noname2901/CampusService/issues/4) [CS-01] Жүйеге кіру, [#5](https://github.com/Noname2901/CampusService/issues/5) [CS-04] Техникалық өтінім беру, [#6](https://github.com/Noname2901/CampusService/issues/6) [CS-08] Өтінім мәртебесін өзгерту, [#7](https://github.com/Noname2901/CampusService/issues/7) [CS-02] Рөлді тағайындау, [#8](https://github.com/Noname2901/CampusService/issues/8) [CS-03] Анықтамалықтарды жүргізу, [#9](https://github.com/Noname2901/CampusService/issues/9) [CS-06] Жауапты маманды бекіту, [#10](https://github.com/Noname2901/CampusService/issues/10) [CS-09] Өтінімге түсініктеме қосу, [#11](https://github.com/Noname2901/CampusService/issues/11) [CS-10] Мәртебе тарихын көру, [#12](https://github.com/Noname2901/CampusService/issues/12) [CS-12] Өтінім мәртебесі туралы хабарлама алу, [#13](https://github.com/Noname2901/CampusService/issues/13) [EPIC-CONTROL] Есептілік және экспорт, [#14](https://github.com/Noname2901/CampusService/issues/14) [CS-14] Негізгі есепті қарау, [#15](https://github.com/Noname2901/CampusService/issues/15) Test CampusService MVP workflow, [#23](https://github.com/Noname2901/CampusService/issues/23) [CS-05] Өтінімдер кезегін көру, [#24](https://github.com/Noname2901/CampusService/issues/24) [CS-07] Кезекті сүзу, [#25](https://github.com/Noname2901/CampusService/issues/25) [CS-11] Өз өтінімдерін бақылау, [#26](https://github.com/Noname2901/CampusService/issues/26) [CS-13] Өтінімнің шешілуін растау немесе қайтару, [#27](https://github.com/Noname2901/CampusService/issues/27) [CS-15] Өтінімге фотосурет тіркеу, [#28](https://github.com/Noname2901/CampusService/issues/28) [CS-16] Тағайындалмай кешіккен өтінімдерді белгілеу, [#29](https://github.com/Noname2901/CampusService/issues/29) [CS-17] Есепті CSV форматына экспорттау, [#30](https://github.com/Noname2901/CampusService/issues/30) [CS-18] Email арқылы хабарлама алу |
| Біріктірілген PR | 0 | жоқ |
| Ашылған PR | 0 | жоқ |
| `main`-ға коммит | 0 | жоқ |
| Тақтадағы мәртебе ауысуы (Projects) | 0 | жоқ |
| Deployment | дерек жоқ | GitHub deployments API HTTP 403: рұқсат жоқ |
| Бұғатталған (blocked) | дерек жоқ | репозиторийде «blocked» белгісі жоқ |

REST API тақтадағы мәртебенің мәнін (қай бағаннан қайда) бермейді: тек ауысу болған уақыт белгілі.

## Түйін

_Черновикті qwen2.5-7b-instruct-q4km (Ollama 0.13.0, промпт v2) жазды; әр тұжырым фактілермен тексеріліп, мәтін түзетілді. Тексерген: Claude Code, 05.12.2026; жоба иесі әлі тексермеген._

- **Кезең:** Sprint 2, 21–27.10.2026 (UTC+5).
- **Аяқталған жұмыс:** GitHub бойынша жабылған issue — 0, біріктірілген PR — 0.
- **Ағымдағы күй:** кезең соңында ашық issue — 21; `main`-ға коммит — 0; тақтадағы мәртебе ауысуы — 0.
- **Тәуекел:** blocked — дерек жоқ (репозиторийде белгі жоқ); deployment — дерек жоқ.
- **ЛЗ9 кестесімен салыстыру:** ЛЗ9 симуляция кестесінде бұл спринтте Done — 5 ([#9](https://github.com/Noname2901/CampusService/issues/9), [#10](https://github.com/Noname2901/CampusService/issues/10), [#11](https://github.com/Noname2901/CampusService/issues/11), [#12](https://github.com/Noname2901/CampusService/issues/12), [#14](https://github.com/Noname2901/CampusService/issues/14)), бірақ GitHub-та бесеуі де 28.10.2026 жабылған. Кестедегі орташа цикл 2,8 күн #9 күндеріне қайшы (күндерден — 3,2 күн), WIP 3,6 CFD-ге қайшы (1,7). [#15](https://github.com/Noname2901/CampusService/issues/15) әлі ашық — кестемен сәйкес. Журнал A07, A08, A10, A11.
- **Дереккөз:** GitHub REST API суреті (05.12.2026), сандарды скрипт есептеді.

## ЖИ қолдануы туралы

ЖИ құралы: qwen2.5-7b-instruct-q4km (Ollama 0.13.0, промпт v2), тек түйін мәтінінің черновигі үшін. Сандар, тізімдер және сілтемелер — `pm/status_report.py` скриптінен. Фактілерді тексерген: Claude Code, 05.12.2026; жоба иесі әлі тексермеген. Тексеру журналы: `inaccuracy_log.md`.
