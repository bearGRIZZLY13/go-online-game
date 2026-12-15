# 3. Аналитика поведения системы

## 3.1. Цель раздела
Детализировать сценарии работы пользователей и формализовать состояния системы с помощью диаграмм UML/Mermaid.

## 3.2. Детализация функций

### FR-1. Создание комнаты (`create_room`)
- **Актор:** Игрок.
- **Вход:** JSON `{"type": "create_room"}`.
- **Выход:** JSON `{"type": "room_created", "room_id": "XXXXXX"}` и `{"type": "joined", ...}`.
- **Бизнес-правила:** генерируется уникальный 6-символьный код (`uuid4()[:6].upper()`); создатель получает цвет `black` (`1`).

### FR-2. Подключение к комнате (`join_room`)
- **Актор:** Второй игрок.
- **Вход:** JSON `{"type": "join_room", "room_id": "XXXXXX"}`.
- **Выход:** `joined` для подключившегося и `game_started` для обоих.
- **Бизнес-правила:** в комнате максимум 2 игрока; если игроков уже 2 — ошибка; подключившийся получает `white` (`2`).

### FR-3. Совершение хода (`make_move`)
- **Актор:** Игрок.
- **Вход:** JSON `{"type": "make_move", "x": int, "y": int}`.
- **Выход:** `board_update` с матрицей 9×9 и новым `current_turn`.
- **Бизнес-правила:**
  1. Игра должна быть в статусе `in_progress`.
  2. Цвет игрока должен совпадать с `current_turn`.
  3. Координаты в диапазоне `[0..8]`, клетка пуста (`0`).
  4. После хода очередь меняется: `current_turn = 3 - current_turn`.

## 3.3. Диаграммы поведения

### Диаграмма вариантов использования (Use Case)
```mermaid
usecaseDiagram
    actor Игрок
    Игрок --> (Создать комнату)
    Игрок --> (Подключиться к комнате)
    Игрок --> (Сделать ход)
    Игрок --> (Сдаться)
```

### Диаграмма последовательности (Sequence) — подключение и ход
```mermaid
sequenceDiagram
    participant К1 as Клиент 1 (Чёрные)
    participant S as Сервер (GameRoom)
    participant К2 as Клиент 2 (Белые)

    К1->>S: create_room
    S-->>К1: room_created(23F7EF) + joined(black)
    К2->>S: join_room(23F7EF)
    S-->>К2: joined(white)
    S-->>К1: game_started(board, current_turn=1)
    S-->>К2: game_started(board, current_turn=1)

    К1->>S: make_move(x=1, y=1)
    S->>S: Проверка очереди и клетки
    S-->>К1: board_update(current_turn=2)
    S-->>К2: board_update(current_turn=2)

    К2->>S: make_move(x=0, y=0)
    S->>S: Проверка очереди и клетки
    S-->>К1: board_update(current_turn=1)
    S-->>К2: board_update(current_turn=1)
```

### Диаграмма состояний (State) комнаты
```mermaid
stateDiagram-v2
    [*] --> waiting : create_room
    waiting --> in_progress : join_room (2-й игрок)
    in_progress --> finished : surrender / disconnect
    finished --> [*]
```