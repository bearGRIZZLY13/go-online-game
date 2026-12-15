# 4. Архитектура системы

## 4.1. Цель раздела
Описать компонентную и классовую структуру приложения, распределение ответственности между клиентом и сервером, а также формат сетевого протокола.

## 4.2. Ключевые архитектурные решения
1. **Авторитарный сервер:** вся игровая логика (правила, дыхания, захваты, ко, подсчёт территории) выполняется на сервере. Клиент только отображает состояние и отправляет намерения.
2. **WebSocket + JSON:** двусторонний постоянный канал связи для мгновенной синхронизации доски и чата.
3. **In-memory комнаты:** словарь `rooms = {}` на сервере хранит активные `GameRoom`; при отключении всех участников комната удаляется.
4. **Canvas-рендеринг:** доска 19×19 рисуется программно на `<canvas>` в дубовой палитре, что даёт гибкость отрисовки линий, звёздных точек и камней.

## 4.3. C4-диаграммы

### Уровень 1: System Context
```mermaid
C4Context
    title Контекст системы GO Online 19x19
    Person(player, "Игрок", "Пользователь браузера (локально или в локальной сети)")
    System(goOnline, "GO Online 19x19", "Веб-приложение для игры в Го в реальном времени")
    Rel(player, goOnline, "Играет через браузер", "WebSocket / HTTP")
```

### Уровень 2: Container
```mermaid
C4Container
    title Контейнеры GO Online 19x19
    Person(player, "Игрок")
    Container(client, "Веб-клиент", "HTML5 Canvas, CSS3, JS", "Отрисовка доски 19x19, чат, отправка JSON-команд")
    Container(server, "WebSocket-сервер", "Python 3.8, websockets 13.1", "Комнаты, правила Го, подсчёт очков, маршрутизация чата")
    Rel(player, client, "Открывает в браузере", "file:// / HTTP")
    Rel(client, server, "Обменивается JSON-сообщениями", "ws://localhost:8765 или ws://<IP>:8765")
```

## 4.4. Диаграмма классов серверной части

```mermaid
classDiagram
    class Board {
        +int size = 19
        +int[][] grid
        +tuple ko_state
        +snapshot() tuple
        +in_bounds(x, y) bool
        +get_group(x, y, grid) (set, set)
        +try_place_stone(x, y, color) (bool, str, int)
        +pass_move()
        +compute_territory() (int, int)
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
        +dict captures
        +dict remaining_stones
        +int consecutive_passes
        +list last_move
        +state_payload(extra) dict
        +send_to(player, message)
        +broadcast(message)
        +add_player(websocket) Player
        +make_move(player, x, y)
        +pass_turn(player)
        +finish_by_scoring()
        +handle_surrender(player)
        +chat(player, text)
        +remove_player(websocket)
    }

    GameRoom "1" *-- "1" Board
    GameRoom "1" *-- "0..2" Player
```

## 4.5. Протокол WebSocket-сообщений (JSON)

| Направление | `type` | Поля | Назначение |
| :--- | :--- | :--- | :--- |
| Клиент → Сервер | `create_room` | — | Создать новую комнату |
| Клиент → Сервер | `join_room` | `room_id` | Войти в комнату по 6-символьному ID |
| Клиент → Сервер | `make_move` | `x`, `y` | Поставить камень в точку пересечения |
| Клиент → Сервер | `pass` | — | Пропустить ход |
| Клиент → Сервер | `chat` | `text` | Отправить сообщение в чат комнаты |
| Клиент → Сервер | `surrender` | — | Сдаться |
| Сервер → Клиент | `room_created` | `room_id` | Подтверждение создания комнаты |
| Сервер → Клиент | `joined` | `room_id`, `color` | Подтверждение входа и цвет камней |
| Сервер → Клиент | `game_started` | `board`, `board_size`, `current_turn`, `captures`, `remaining_stones` | Старт партии |
| Сервер → Клиент | `board_update` | `board`, `current_turn`, `captures`, `remaining_stones`, `last_move`, `message` | Обновление состояния после хода/паса |
| Сервер → Клиент | `chat` | `color`, `text` | Доставка сообщения чата |
| Сервер → Клиент | `game_over` | `reason`, `winner`, `message`, `black_score`, `white_score`, `komi`, `captures` | Завершение партии |
| Сервер → Клиент | `error` | `message` | Ошибка валидации / комнаты |

## 4.6. Сетевая топология
- Сервер запускается на `0.0.0.0:8765` — принимает подключения со всех сетевых интерфейсов.
- Локально клиент подключается к `ws://localhost:8765`.
- В локальной сети клиент подключается к `ws://<IPv4-сервера>:8765` (порт 8765 должен быть разрешён в брандмауэре).