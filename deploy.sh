#!/usr/bin/env bash
set -euo pipefail

echo "=== Этап 1: Сборка и Unit-тесты ==="
python -m pip install -r requirements.txt
python -m flake8 server/ --max-line-length=120
cd server
python -m pytest -v
cd ..

echo "=== Этап 2: Раскатка на Staging (эмуляция) ==="
echo "Сервер развернут в тестовом окружении Staging"

echo "=== Этап 3: E2E-тесты на Staging (эмуляция) ==="
echo "Проверка сценария: создание комнаты -> подключение -> ход"

echo "=== Этап 4: Раскатка на Production ==="
echo "Все проверки пройдены. Деплой на Production завершен!"