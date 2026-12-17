# 7. Внедрение и запуск

## 7.1. Цель раздела
Описать реальную раскатку приложения в два контура (Staging и Production) с использованием Docker, запуск E2E-тестов против Staging, мониторинг, поддержку и воспроизводимость сборок.

## 7.2. Перечень технологий
- Python 3.8, `websockets==13.1`, `pytest==8.3.5`, `flake8==4.0.1`.
- Docker и Docker Compose (два контура).
- GitHub Actions (CI/CD), `ubuntu-22.04`, артефакты образов.
- Healthcheck-скрипт на Python, проверяющий WebSocket-рукопожатие и `create_room`.
- Логи Docker, healthcheck-статусы контейнеров.

## 7.3. Воспроизводимая сборка (Docker)
- `Dockerfile` на базе `python:3.8-slim` устанавливает зависимости, копирует `server/` и `client/`.
- Сборка версионируется тегом `go-online-game:${{ github.sha }}` и `latest`.
- Образ сохраняется как артефакт `image.tar.gz` и передаётся между job-ами пайплайна.

## 7.4. Раздельные контуры Staging и Production
- **Staging:** `docker-compose.staging.yml`, контейнер `go-staging`, порт хоста `8765`, `APP_ENV=staging`.
- **Production:** `docker-compose.production.yml`, контейнер `go-production`, порт хоста `8766`, `APP_ENV=production`.
- Конфигурация вынесена из кода: `WS_HOST`, `WS_PORT`, `APP_ENV`, `HEALTHCHECK_URL` задаются через переменные окружения Compose.
- Секреты в учебном проекте отсутствуют; при добавлении БД/внешних сервисов пароли хранятся в GitHub Environments `staging`/`production` и не попадают в репозиторий.

## 7.5. Пайплайн CI/CD (4 шага)
1. **Сборка и unit-тесты (`build-and-test`):** `flake8`, `pytest`, `docker build`, сохранение образа.
2. **Раскатка Staging (`staging-and-e2e`):** загрузка образа, тег `:staging`, `docker compose up`, ожидание `healthy`.
3. **E2E на Staging (`staging-and-e2e`):** `pytest tests/e2e -v` против `ws://localhost:8765`.
4. **Раскатка Production (`production`):** зависит от успеха E2E; тег `:production`, `docker compose up`, ожидание `healthy`.

Если E2E падает, job `production` не запускается — это гарантирует, что дефектная сборка не попадёт в Production.

## 7.6. Мониторинг и обнаружение сбоев
- В каждом контейнере настроен `healthcheck`: `python server/healthcheck.py` подключается к WebSocket, отправляет `create_room` и ждёт `room_created`.
- При неуспехе healthcheck контейнер помечается `unhealthy`; пайплайн на шаге ожидания healthcheck не пропускает сборку дальше.
- Логи приложения доступны через `docker logs go-staging` / `docker logs go-production` и сохраняются в логах GitHub Actions.
- В реальном проекте рекомендуется подключить Prometheus/Grafana или Sentry; в учебном достаточно healthcheck + логов.

## 7.7. Процесс поддержки
- Обновление зависимостей — через изменение `requirements.txt` и новый коммит в `main`.
- Откат — `git revert` проблемного коммита и повторный прогон пайплайна; либо перезапуск предыдущего тега образа.
- Регламент: все изменения проходят через PR и зелёный CI; прямой push в `main` запрещён.
- Резервное копирование не требуется, пока состояние in-memory; при переходе на БД — регулярные дампы.

## 7.8. Скриншоты прогонов (приложить к отчёту)
1. **Успешный прогон:** вкладка Actions → последний запуск, видны зелёные job-ы `build-and-test`, `staging-and-e2e`, `production`.
2. **Остановка ошибкой до Production:** специально сломанный E2E-тест (например, изменить ожидаемый тип сообщения) → job `staging-and-e2e` красный, job `production` не запущен (серый/отсутствует). После скриншота ошибку откатить.

Инструкция: сделай коммит с ошибкой в `tests/e2e/test_game_flow.py` (например, `assert False`), запушь, дождись падения, сделай скриншот; затем исправь и запушь — получишь скриншот успешного прогона.

## 7.9. Журнал использования LLM
Подробно — в `docs/llm_log.md`. Кратко: LLM дал черновик `ci.yml` и `deploy.sh`; самостоятельно выполнены переход на Docker-контуры, healthcheck, E2E-тест, исправление `flake8`, фиксация `ubuntu-22.04`.