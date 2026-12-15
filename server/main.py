import asyncio
import json
import uuid
import websockets


class Board:
    """Класс игровой доски 9x9."""

    def __init__(self, size=9):
        self.size = size
        # 0 - пусто, 1 - чёрный камень, 2 - белый камень
        self.grid = [[0 for _ in range(size)] for _ in range(size)]

    def is_valid_move(self, x, y):
        """Проверяет, можно ли поставить камень в клетку (x, y)."""
        if not (0 <= x < self.size and 0 <= y < self.size):
            return False
        return self.grid[y][x] == 0

    def place_stone(self, x, y, color):
        """Ставит камень цвета color (1 или 2) в клетку (x, y)."""
        if not self.is_valid_move(x, y):
            return False
        self.grid[y][x] = color
        return True


class Player:
    """Класс игрока (хранит соединение и цвет камней)."""

    def __init__(self, websocket, color):
        self.id = str(uuid.uuid4())[:6]
        self.websocket = websocket
        self.color = color  # 1 - black, 2 - white


class GameRoom:
    """Игровая комната на двух игроков."""

    def __init__(self, room_id):
        self.id = room_id
        self.players = []  # список объектов Player
        self.board = Board(9)
        self.current_turn = 1  # 1 - ходят чёрные, 2 - ходят белые
        self.status = "waiting"  # waiting / in_progress / finished

    async def send_to(self, player, message):
        """Отправить JSON-сообщение конкретному игроку."""
        try:
            await player.websocket.send(json.dumps(message))
        except websockets.exceptions.ConnectionClosed:
            pass

    async def broadcast(self, message):
        """Отправить JSON-сообщение всем игрокам комнаты."""
        for player in self.players:
            await self.send_to(player, message)

    async def add_player(self, websocket):
        """Добавляет игрока в комнату. Возвращает объект Player или None."""
        if len(self.players) >= 2:
            await websocket.send(json.dumps({
                "type": "error",
                "message": "Комната уже заполнена (максимум 2 игрока)"
            }))
            return None

        # Первому игроку достаются чёрные камни (1), второму — белые (2)
        color = 1 if len(self.players) == 0 else 2
        player = Player(websocket, color)
        self.players.append(player)

        await self.send_to(player, {
            "type": "joined",
            "room_id": self.id,
            "color": "black" if color == 1 else "white"
        })

        # Если собралось 2 игрока — стартуем игру!
        if len(self.players) == 2:
            self.status = "in_progress"
            await self.broadcast({
                "type": "game_started",
                "board": self.board.grid,
                "current_turn": self.current_turn,
                "message": "Игра началась! Ходят чёрные."
            })

        return player

    async def make_move(self, player, x, y):
        """Обрабатывает ход игрока."""
        if self.status != "in_progress":
            await self.send_to(player, {
                "type": "error",
                "message": "Игра ещё не началась или уже завершена"
            })
            return

        if player.color != self.current_turn:
            await self.send_to(player, {
                "type": "error",
                "message": "Сейчас не ваш ход"
            })
            return

        if not self.board.place_stone(x, y, player.color):
            await self.send_to(player, {
                "type": "error",
                "message": "Нельзя поставить камень в эту клетку"
            })
            return

        # Меняем очередь хода: 1 -> 2, 2 -> 1
        self.current_turn = 3 - self.current_turn

        # Рассылаем новую доску обоим игрокам
        await self.broadcast({
            "type": "board_update",
            "board": self.board.grid,
            "current_turn": self.current_turn
        })

    async def handle_surrender(self, player):
        """Игрок сдаётся — игра завершается."""
        if self.status == "in_progress":
            self.status = "finished"
            winner = "белые" if player.color == 1 else "чёрные"
            await self.broadcast({
                "type": "game_over",
                "message": f"Игрок сдался. Победили {winner}!"
            })

    async def remove_player(self, websocket):
        """Удаляет отключившегося игрока."""
        self.players = [p for p in self.players if p.websocket != websocket]
        if self.status == "in_progress":
            self.status = "finished"
            await self.broadcast({
                "type": "game_over",
                "message": "Соперник отключился. Игра завершена."
            })


# Словарь всех активных комнат на сервере: { "room_id": GameRoom }
rooms = {}


async def handler(websocket):
    """Главная функция, которая обслуживает одного подключившегося клиента."""
    current_room = None
    current_player = None

    try:
        async for raw_message in websocket:
            data = json.loads(raw_message)
            msg_type = data.get("type")

            if msg_type == "create_room":
                room_id = str(uuid.uuid4())[:6].upper()
                room = GameRoom(room_id)
                rooms[room_id] = room
                current_room = room
                current_player = await room.add_player(websocket)

                await websocket.send(json.dumps({
                    "type": "room_created",
                    "room_id": room_id
                }))

            elif msg_type == "join_room":
                room_id = data.get("room_id", "").strip().upper()
                if room_id not in rooms:
                    await websocket.send(json.dumps({
                        "type": "error",
                        "message": "Комната с таким ID не найдена"
                    }))
                    continue

                room = rooms[room_id]
                player = await room.add_player(websocket)
                if player is not None:
                    current_room = room
                    current_player = player

            elif msg_type == "make_move":
                if current_room and current_player:
                    await current_room.make_move(
                        current_player, int(data["x"]), int(data["y"])
                    )
                else:
                    await websocket.send(json.dumps({
                        "type": "error",
                        "message": "Вы не находитесь в комнате"
                    }))

            elif msg_type == "surrender":
                if current_room and current_player:
                    await current_room.handle_surrender(current_player)

    except websockets.exceptions.ConnectionClosed:
        print("Один из клиентов отключился.")
    finally:
        if current_room:
            await current_room.remove_player(websocket)
            if len(current_room.players) == 0:
                del rooms[current_room.id]
                print(f"Комната {current_room.id} закрыта и удалена.")


async def main():
    async with websockets.serve(handler, "localhost", 8765):
        print("Сервер игры ГО запущен! Адрес: ws://localhost:8765")
        print("Не закрывай это окно, пока играешь.")
        await asyncio.Future()  # держим сервер запущенным вечно


if __name__ == "__main__":
    asyncio.run(main())
    