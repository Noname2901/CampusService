# Результаты проверки репозитория CampusService

**Дата проверки:** 28.10.2026  
**Ответственный:** Ауезханов Нурсейит  
**Проверенный объект:** локальная копия репозитория CampusService.

## 1. Проверка Trivy

**Версия:** 0.76.1

**Команда:**

```powershell
trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL .