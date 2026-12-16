# 3. Аналитика поведения системы

## 3.1. Цель раздела
Формализовать сценарии использования, бизнес-правила игры Го и переходы состояний системы для последующего проектирования архитектуры.

## 3.2. Детализация функций и бизнес-правила

### FR-1. Создание комнаты (`create_room`)
- **Актор:** Игрок.
- **Вход:** `{"type": "create_room"}`.
- **Выход:** `{"type": "room_created", "room_id": "XXXXXX"}` и `{"type": "joined", "room_id": "...", "color": "black"}`.
- **Правила:** ID генерируется из `uuid4()[:6].upper()`, должен быть уникальным в словаре `rooms`.

### FR-2. Подключение к комнате (`join_room`)
- **Актор:** Второй игрок.
- **Вход:** `{"type": "join_room", "room_id": "XXXXXX"}`.
- **Выход:** `joined` для второго игрока и `game_started` обоим.
- **Правила:** максимум 2 игрока в комнате; при входе второго игрока `status` меняется с `waiting` на `in_progress`, чёрные (`1`) ходят первыми.

### FR-3. Постановка камня (`make_move`)
- **Актор:** Игрок.
- **Вход:** `{"type": "make_move", "x": int, "y": int}`.
- **Выход:** `board_update` с новой сеткой, `captures`, `remaining_stones`, `current_turn`, `last_move` или `error`.
- **Правила:**
  1. Партия должна быть `in_progress`.
  2. Ходящий цвет должен совпадать с `current_turn`.
  3. У игрока должен быть запас камней (`remaining_stones[color] > 0`).
  4. Координаты в пределах `0..18`, клетка пуста.

### FR-4. Дыхания и захват групп (`Board.get_group`, `try_place_stone`)
- **Правило:** камень/группа имеет «дыхания» — пустые соседние точки по вертикали и горизонтали (4 направления). Диагонали не учитываются.
- **Алгоритм:** после постановки камня проверяются соседние группы противника; если у группы `0` дыханий, все её камни стираются (`0`), а их число прибавляется к `captures[color]`.

### FR-5. Запрет самоубийства
- Если собственная группа после постановки (и возможных захватов противника) имеет `0` дыханий — ход отклоняется с ошибкой `"Самоубийственный ход запрещён"`, доска не меняется, камень не тратится.

### FR-6. Правило «ко»
- Перед фиксацией хода новая матрица сравнивается с `ko_state` (предыдущее состояние доски). При полном совпадении ход отклоняется с ошибкой `"Правило ко: нельзя повторять предыдущую позицию"`.

### FR-7. Пас и подсчёт очков (`pass_turn`, `finish_by_scoring`)
- Игрок нажимает «Пропустить ход» → `consecutive_passes += 1`, `ko_state` сбрасывается, очередь меняется.
- При `consecutive_passes >= 2` вызывается подсчёт:
  - территория чёрных + захваченные чёрными;
  - территория белых + захваченные белыми + коми `6.5`;
  - победитель определяется по большему счёту.

### FR-8. Чат (`chat`)
- Вход: `{"type": "chat", "text": "..."}`.
- Обрезка до 200 символов, пустые сообщения игнорируются, рассылка обоим игрокам с указанием цвета отправителя.

### FR-9. Сдача и отключение (`surrender`, `remove_player`)
- Сдача текущего игрока присуждает победу сопернику.
- Отключение во время `in_progress` завершает партию сообщением «Соперник отключился».

## 3.3. Диаграммы поведения

### Диаграмма вариантов использования (Use Case)
```mermaid
flowchart LR
    actor["Игрок"]
    uc1(["Создать комнату"])
    uc2(["Присоединиться по ID"])
    uc3(["Поставить камень"])
    uc4(["Пропустить ход"])
    uc5(["Отправить сообщение в чат"])
    uc6(["Сдаться"])

    actor --> uc1
    actor --> uc2
    actor --> uc3
    actor --> uc4
    actor --> uc5
    actor --> uc6
```

### Диаграмма последовательности (Sequence): партия с захватом, пасом и подсчётом
```mermaid
sequenceDiagram
    participant K1 as Клиент 1 (Чёрные)
    participant S as Сервер (GameRoom / Board)
    participant K2 as Клиент 2 (Белые)

    K1->>S: create_room
    S-->>K1: room_created + joined(black)
    K2->>S: join_room(ID)
    S-->>K2: joined(white)
    S-->>K1: game_started(board 19x19, current_turn=1)
    S-->>K2: game_started(board 19x19, current_turn=1)

    K1->>S: make_move(x, y)
    S->>S: try_place_stone: проверка дыханий, захват, суицид, ко
    S-->>K1: board_update(captures, remaining_stones)
    S-->>K2: board_update(captures, remaining_stones)

    K1->>S: chat("Хороший ход!")
    S-->>K2: chat(color="black", text="Хороший ход!")

    K1->>S: pass
    K2->>S: pass
    S->>S: compute_territory() + коми 6.5
    S-->>K1: game_over(black_score, white_score, komi)
    S-->>K2: game_over(black_score, white_score, komi)
```

### Диаграмма состояний (State) комнаты
```mermaid
stateDiagram-v2
    [*] --> waiting : create_room
    waiting --> in_progress : join_room
    in_progress --> in_progress : make_move
    in_progress --> in_progress : chat
    in_progress --> in_progress : pass
    in_progress --> finished : два паса
    in_progress --> finished : surrender
    in_progress --> finished : disconnect
    finished --> [*]
```