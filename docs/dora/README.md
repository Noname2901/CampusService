# ЛЗ10: CI/CD, DORA метрикалары, релиз және кері қайтару

| Артефакт | Файл |
| --- | --- |
| DORA дашборды (4 метрика, 11 бірегей SHA, 20 Live оқиғасы, жақсартулар) | [dashboard.md](dashboard.md) |
| Қайталанатын скрипт | [scripts/dora_metrics.py](../../scripts/dora_metrics.py) — `python3 scripts/dora_metrics.py` (`--check`, `--refresh-github`) |
| Бастапқы деректер | [Render оқиғалары (CSV)](data/render_events_2026-12-02_03.csv), [GitHub API суреті](data/github_merges.json), [lead time (CSV)](data/lead_time.csv) |
| Render Events скриншоттары (UTC+5) | [screenshots/](screenshots/) |
| Релиз жоспары | [docs/release/release-plan.md](../release/release-plan.md) |
| Кері қайтару чек-листі және инцидент журналы | [docs/release/rollback-checklist.md](../release/rollback-checklist.md) |

**Lead time өлшеу тәсілі:** PR merge (GitHub `merged_at`) → сол merge коммитінің Render-дегі бірінші «Deploy live». Render уақыты минутқа дейін, дәлдік ±1 мин.

## CI/CD ЛЗ10 талаптарымен салыстыру (03.12.2026)

| Талап | Күйі | Дәлел / ескерту |
| --- | --- | --- |
| Линтер | **Жоқ** | CI-да ruff/flake8 сияқты линтер жоқ. Бар тексерулер линтер емес: `manage.py check`, `makemigrations --check`, `compilemessages` + `git diff --exit-code` |
| Тесттер | **Иә** | «Django тесттері (PostgreSQL)» job: `python manage.py test tests -v 2` (S3 эмуляторы `moto`-мен); контейнердегі тесттер Compose job-та. `main`-дағы соңғы run: [47165276547](https://github.com/Noname2901/CampusService/actions/runs/47165276547) |
| Сборка | **Иә** | `docker compose build` (Compose job), `collectstatic`. Production образын Render өзі Dockerfile-дан жинайды |
| Тәуелділіктерді сканерлеу | **Жоқ (CI-да)** | Trivy мен Gitleaks бір рет қолмен іске қосылған (ЛЗ7: [scan_results.md](../security/scan_results.md), [gitleaks-report.json](../security/gitleaks-report.json)); CI қадамы жоқ |
| Артефактты жариялау | **Жоқ** | `upload-artifact`, тіркеуге образ жариялау не GitHub Release жоқ |
| `main`-ды қорғау | **Жоқ** | GitHub API: `branches/main` → `protected: false`; branch protection жеке репозиторийде тегін тарифта қолжетімсіз (API 403 «Upgrade to GitHub Pro or make this repository public»). Ішінара орнын басатыны: Render `autoDeployTrigger: checksPass`. 11 SHA бойынша бірінші deploy: 2 — CI-дан кейін, 3 — CI аяқталмай, 6 — CI-мен бір минутта (реті белгісіз) ([dashboard.md](dashboard.md)) |
| CD | **Иә** | Render Blueprint: `autoDeployTrigger: checksPass`, `preDeployCommand: python manage.py migrate --noinput`, `/health/` health check |
| DORA есебін тексеру | **Иә (осы PR)** | CI қадамы `python3 scripts/dora_metrics.py --check` |
