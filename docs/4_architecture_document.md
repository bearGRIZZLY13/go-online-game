# 4. Архитектура системы

## 4.1. Цель раздела
Описать компонентную структуру, обосновать архитектурные решения, сравнить альтернативы, оценить риски и связать архитектуру с требованиями FR/NFR.

## 4.2. Ключевые архитектурные решения
1. **Авторитарный сервер:** правила, дыхания, захваты, ко и подсчёт территории выполняются только на сервере; клиент отображает состояние и шлёт намерения.
2. **WebSocket + JSON:** постоянный двусторонний канал для синхронизации доски и чата.
3. **In-memory комнаты (`rooms = {}`):** быстрое хранение короткоживущих партий без СУБД.
4. **Canvas-рендеринг 19×19:** программная отрисовка линий, звёздных точек и камней.

## 4.3. C4-диаграммы (читаемые, короткие подписи)

### Context
```mermaid
%%{init: {'theme':'base', 'themeVariables': {'fontSize':'14px'}}}%%
flowchart LR
    P["Игрок<br/>(браузер)"]
    S["GO Online<br/>(веб-приложение)"]
    P -->|"WebSocket / HTTP"| S
```

### Container
```mermaid
%%{init: {'theme':'base', 'themeVariables': {'fontSize':'14px'}}}%%
flowchart TB
    P["Игрок"]
    subgraph C["Веб-клиент"]
        UI["Canvas 19×19<br/>чат, кнопки"]
    end
    subgraph S["WebSocket-сервер (Python 3.8)"]
        H["handler"]
        GR["GameRoom"]
        BD["Board"]
    end
    P -->|"браузер"| UI
    UI -->|"JSON / ws://host:8765"| H
    H --> GR --> BD
```

### Component (C4 Component, адаптировано в flowchart)
```mermaid
%%{init: {'theme':'base', 'themeVariables': {'fontSize':'14px'}}}%%
flowchart TB
    subgraph CLIENT["Веб-клиент"]
        WS_CL["WS Client"]
        REN["Canvas Renderer"]
        CHAT["Chat UI"]
    end
    subgraph SERVER["WebSocket-сервер"]
        HANDLER["handler<br/>маршрутизация JSON"]
        ROOM["GameRoom<br/>очередь, статус, счёт"]
        BOARD["Board<br/>дыхания, захват, ко, территория"]
        PLAYER["Player<br/>ws, color, id"]
    end
    WS_CL -->|"JSON"| HANDLER
    HANDLER --> ROOM
    ROOM --> BOARD
    ROOM --> PLAYER
    REN --> WS_CL
    CHAT --> WS_CL
```

## 4.4. Архитектурные решения и альтернативы

| Решение | Альтернатива | Почему выбрано | Связь с FR/NFR |
| :--- | :--- | :--- | :--- |
| WebSocket + JSON | HTTP polling / REST | Двусторонний real-time, меньше задержка и overhead | FR-3, FR-7, FR-8; NFR производительность |
| Авторитарный сервер | Клиентская валидация | Защита от читерства, единое состояние | FR-4…FR-7; NFR надёжность |
| In-memory `rooms = {}` | PostgreSQL/Redis | Скорость MVP, нет транзакций для коротких партий | FR-1, FR-2; ограничение MVP |
| Canvas 19×19 | DOM-таблица 361 ячейка | Быстрее отрисовка, гибкие градиенты и клики | NFR удобство, производительность |
| Python + `websockets` | Node.js / Go | Быстрый прототип, читаемый `asyncio` | FR-1…FR-9; NFR совместимость |

## 4.5. Технические риски и меры снижения

| Риск | Проявление | Мера снижения |
| :--- | :--- | :--- |
| Гонка ходов | Два `make_move` одновременно | Один event loop, синхронная проверка до `await`; смена `current_turn` до broadcast |
| Утечка памяти комнат | Комнаты не удаляются | Удаление при `len(players)==0` |
| Некорректный JSON | `json.loads`/`int()` падают | В развитии — `try/except`, Pydantic-схемы, rate limiting |
| Отсутствие TLS | `ws://` без шифрования | В продакшене `wss://` + Nginx reverse proxy |
| Короткий ID комнаты | Подбор ID | В развитии — длинный криптостойкий токен + аутентификация |
| Нет горизонтального масштабирования | Второй сервер не видит комнаты | Вынести `rooms` в Redis, sticky sessions/pub-sub |

## 4.6. Трассируемость FR → компонент/класс

| FR | Компонент/класс | Архитектурное решение |
| :--- | :--- | :--- |
| FR-1 | `handler`, `GameRoom.add_player` | WebSocket, авторитарный сервер |
| FR-2 | `handler`, `GameRoom.add_player` | WebSocket, in-memory комнаты |
| FR-3 | `GameRoom.make_move`, `Board.try_place_stone` | Авторитарная проверка на сервере |
| FR-4 | `Board.get_group` | Доменная логика в `Board` |
| FR-5 | `Board.try_place_stone` | Доменная логика в `Board` |
| FR-6 | `Board.ko_state` | Доменная логика в `Board` |
| FR-7 | `GameRoom.pass_turn`, `finish_by_scoring` | Серверный подсчёт, broadcast `game_over` |
| FR-8 | `GameRoom.chat` | WebSocket broadcast |
| FR-9 | `GameRoom.handle_surrender`, `remove_player` | Обработка `ConnectionClosed` |

## 4.7. Сетевая топология
- Сервер: `websockets.serve(handler, "0.0.0.0", 8765)`.
- Локально: `ws://localhost:8765`; в LAN: `ws://<IPv4>:8765`.

## 4.8. Журнал использования LLM
Подробно — в `docs/llm_log.md`. Кратко: LLM дал каркас классов и черновики C4; самостоятельно заменены C4 на читаемые flowchart, обоснованы альтернативы, добавлены риски и трассируемость.