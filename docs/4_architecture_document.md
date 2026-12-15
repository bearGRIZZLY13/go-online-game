# 4. Архитектура системы

## 4.1. Цель раздела
Описать компонентную структуру, классы серверной логики и протокол обмена сообщениями между клиентом и сервером.

## 4.2. C4-диаграммы

### Уровень 1: System Context
```mermaid
C4Context
    title Контекст системы GO Online
    Person(player, "Игрок", "Пользователь браузера, играющий в Го")
    System(goOnline, "GO Online", "Клиент-серверное веб-приложение для игры в Го")
    Rel(player, goOnline, "Играет через браузер", "WebSocket / HTTP")
```

### Уровень 2: Containers
```mermaid
C4Container
    title Контейнеры GO Online
    Person(player, "Игрок")
    Container(client, "Веб-клиент", "HTML5, CSS3, JavaScript", "Отрисовка доски 9x9, ввод ID комнаты, отправка ходов")
    Container(server, "WebSocket-сервер", "Python 3.8, websockets 13.1", "Хранит комнаты в памяти, валидирует ходы, рассылает обновления")
    Rel(player, client, "Открывает в браузере", "file://")
    Rel(client, server, "JSON-сообщения", "ws://localhost:8765")
```

**Ключевое архитектурное решение:** сервер является **авторитарным (authoritative)**. Клиент не хранит истинное состояние правил, а лишь отображает матрицу `board` и отправляет намерения `make_move`. Все проверки выполняются на сервере в классе `GameRoom`.

## 4.3. Диаграмма классов серверной части

```mermaid
classDiagram
    class Board {
        +int size = 9
        +int[][] grid
        +is_valid_move(x, y) bool
        +place_stone(x, y, color) bool
    }

    class Player {
        +str id
        +WebSocket websocket
        +int color
    }

    class GameRoom {
        +str id
        +Player[] players
        +Board board
        +int current_turn
        +str status
        +send_to(player, message)
        +broadcast(message)
        +add_player(websocket) Player
        +make_move(player, x, y)
        +handle_surrender(player)
        +remove_player(websocket)
    }

    GameRoom "1" *-- "1" Board
    GameRoom "1" *-- "0..2" Player
```

## 4.4. Протокол WebSocket-сообщений (JSON)

| Направление | `type` | Поля | Назначение |
| :--- | :--- | :--- | :--- |
| Клиент → Сервер | `create_room` | — | Создать новую комнату |
| Клиент → Сервер | `join_room` | `room_id` | Войти в существующую комнату |
| Клиент → Сервер | `make_move` | `x`, `y` | Поставить камень в клетку |
| Клиент → Сервер | `surrender` | — | Сдаться |
| Сервер → Клиент | `room_created` | `room_id` | Подтверждение создания комнаты |
| Сервер → Клиент | `joined` | `room_id`, `color` | Подтверждение входа и цвет игрока |
| Сервер → Клиент | `game_started` | `board`, `current_turn` | Старт партии (2 игрока в сборе) |
| Сервер → Клиент | `board_update` | `board`, `current_turn` | Обновление доски после хода |
| Сервер → Клиент | `game_over` | `message` | Завершение игры (сдача/отключение) |
| Сервер → Клиент | `error` | `message` | Ошибка валидации или комнаты |