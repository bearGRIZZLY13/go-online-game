import asyncio
import json
import os
import uuid
import websockets

BOARD_SIZE = 19
KOMI = 6.5
BLACK_STONES = 181
WHITE_STONES = 180


class Board:
    def __init__(self, size=BOARD_SIZE):
        self.size = size
        self.grid = [[0] * size for _ in range(size)]
        self.ko_state = None

    def snapshot(self):
        return tuple(tuple(row) for row in self.grid)

    def in_bounds(self, x, y):
        return 0 <= x < self.size and 0 <= y < self.size

    def get_group(self, x, y, grid=None):
        if grid is None:
            grid = self.grid
        color = grid[y][x]
        if color == 0:
            return set(), set()
        stones = set()
        liberties = set()
        stack = [(x, y)]
        visited = set()
        while stack:
            cx, cy = stack.pop()
            if (cx, cy) in visited:
                continue
            visited.add((cx, cy))
            stones.add((cx, cy))
            for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if 0 <= nx < self.size and 0 <= ny < self.size:
                    if grid[ny][nx] == 0:
                        liberties.add((nx, ny))
                    elif grid[ny][nx] == color and (nx, ny) not in visited:
                        stack.append((nx, ny))
        return stones, liberties

    def try_place_stone(self, x, y, color):
        if not self.in_bounds(x, y):
            return False, "Координаты вне доски", 0
        if self.grid[y][x] != 0:
            return False, "Клетка уже занята", 0

        old_state = self.snapshot()
        new_grid = [row[:] for row in self.grid]
        new_grid[y][x] = color

        captured = 0
        opponent = 3 - color
        checked = set()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < self.size and 0 <= ny < self.size:
                if new_grid[ny][nx] == opponent and (nx, ny) not in checked:
                    stones, liberties = self.get_group(nx, ny, new_grid)
                    checked |= stones
                    if len(liberties) == 0:
                        for sx, sy in stones:
                            new_grid[sy][sx] = 0
                        captured += len(stones)

        own_stones, own_liberties = self.get_group(x, y, new_grid)
        if len(own_liberties) == 0:
            return False, "Самоубийственный ход запрещён", 0

        new_state = tuple(tuple(row) for row in new_grid)
        if self.ko_state is not None and new_state == self.ko_state:
            return False, "Правило ко: нельзя повторять предыдущую позицию", 0

        self.grid = new_grid
        self.ko_state = old_state
        return True, "", captured

    def pass_move(self):
        self.ko_state = None

    def compute_territory(self):
        visited = [[False] * self.size for _ in range(self.size)]
        black_territory = 0
        white_territory = 0
        for y in range(self.size):
            for x in range(self.size):
                if self.grid[y][x] == 0 and not visited[y][x]:
                    region = []
                    adjacent_colors = set()
                    stack = [(x, y)]
                    visited[y][x] = True
                    while stack:
                        cx, cy = stack.pop()
                        region.append((cx, cy))
                        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                            if 0 <= nx < self.size and 0 <= ny < self.size:
                                if self.grid[ny][nx] == 0:
                                    if not visited[ny][nx]:
                                        visited[ny][nx] = True
                                        stack.append((nx, ny))
                                else:
                                    adjacent_colors.add(self.grid[ny][nx])
                    if adjacent_colors == {1}:
                        black_territory += len(region)
                    elif adjacent_colors == {2}:
                        white_territory += len(region)
        return black_territory, white_territory


class Player:
    def __init__(self, websocket, color):
        self.id = str(uuid.uuid4())[:6]
        self.websocket = websocket
        self.color = color


class GameRoom:
    def __init__(self, room_id):
        self.id = room_id
        self.players = []
        self.board = Board(BOARD_SIZE)
        self.current_turn = 1
        self.status = "waiting"
        self.captures = {1: 0, 2: 0}
        self.remaining_stones = {1: BLACK_STONES, 2: WHITE_STONES}
        self.consecutive_passes = 0
        self.last_move = None

    def state_payload(self, extra=None):
        payload = {
            "board": self.board.grid,
            "board_size": self.board.size,
            "current_turn": self.current_turn,
            "captures": self.captures,
            "remaining_stones": self.remaining_stones,
            "consecutive_passes": self.consecutive_passes,
            "last_move": self.last_move,
        }
        if extra:
            payload.update(extra)
        return payload

    async def send_to(self, player, message):
        try:
            await player.websocket.send(json.dumps(message))
        except websockets.exceptions.ConnectionClosed:
            pass

    async def broadcast(self, message):
        for player in self.players:
            await self.send_to(player, message)

    async def add_player(self, websocket):
        if len(self.players) >= 2:
            await websocket.send(json.dumps({"type": "error", "message": "Комната заполнена"}))
            return None
        color = 1 if len(self.players) == 0 else 2
        player = Player(websocket, color)
        self.players.append(player)
        await self.send_to(player, {
            "type": "joined",
            "room_id": self.id,
            "color": "black" if color == 1 else "white",
        })
        if len(self.players) == 2:
            self.status = "in_progress"
            await self.broadcast(self.state_payload({
                "type": "game_started",
                "message": "Игра началась! Ходят чёрные.",
            }))
        return player

    async def make_move(self, player, x, y):
        if self.status != "in_progress":
            await self.send_to(player, {"type": "error", "message": "Игра не активна"})
            return
        if player.color != self.current_turn:
            await self.send_to(player, {"type": "error", "message": "Сейчас не ваш ход"})
            return
        if self.remaining_stones[player.color] <= 0:
            await self.send_to(player, {"type": "error", "message": "У вас закончились камни"})
            return

        ok, err, captured = self.board.try_place_stone(x, y, player.color)
        if not ok:
            await self.send_to(player, {"type": "error", "message": err})
            return

        self.remaining_stones[player.color] -= 1
        self.captures[player.color] += captured
        self.consecutive_passes = 0
        self.last_move = [x, y]
        self.current_turn = 3 - self.current_turn

        msg = "Ход сделан."
        if captured > 0:
            msg = f"Захвачено камней: {captured}."
        await self.broadcast(self.state_payload({
            "type": "board_update",
            "message": msg,
        }))

    async def pass_turn(self, player):
        if self.status != "in_progress":
            await self.send_to(player, {"type": "error", "message": "Игра не активна"})
            return
        if player.color != self.current_turn:
            await self.send_to(player, {"type": "error", "message": "Сейчас не ваш ход"})
            return

        self.board.pass_move()
        self.consecutive_passes += 1
        self.current_turn = 3 - self.current_turn

        if self.consecutive_passes >= 2:
            await self.finish_by_scoring()
        else:
            await self.broadcast(self.state_payload({
                "type": "board_update",
                "message": "Игрок пропустил ход.",
            }))

    async def finish_by_scoring(self):
        black_territory, white_territory = self.board.compute_territory()
        black_score = black_territory + self.captures[1]
        white_score = white_territory + self.captures[2] + KOMI
        if black_score > white_score:
            winner = "black"
            winner_ru = "чёрные"
        else:
            winner = "white"
            winner_ru = "белые"
        self.status = "finished"
        await self.broadcast({
            "type": "game_over",
            "reason": "scoring",
            "winner": winner,
            "message": f"Игра окончена. Победили {winner_ru}!",
            "black_score": black_score,
            "white_score": white_score,
            "black_territory": black_territory,
            "white_territory": white_territory,
            "captures": self.captures,
            "komi": KOMI,
        })

    async def handle_surrender(self, player):
        if self.status != "in_progress":
            return
        self.status = "finished"
        winner = "white" if player.color == 1 else "black"
        winner_ru = "белые" if winner == "white" else "чёрные"
        await self.broadcast({
            "type": "game_over",
            "reason": "surrender",
            "winner": winner,
            "message": f"Игрок сдался. Победили {winner_ru}!",
        })

    async def chat(self, player, text):
        text = str(text).strip()
        if not text:
            return
        if len(text) > 200:
            text = text[:200]
        await self.broadcast({
            "type": "chat",
            "color": "black" if player.color == 1 else "white",
            "text": text,
        })

    async def remove_player(self, websocket):
        self.players = [p for p in self.players if p.websocket != websocket]
        if self.status == "in_progress":
            self.status = "finished"
            await self.broadcast({
                "type": "game_over",
                "reason": "disconnect",
                "message": "Соперник отключился. Игра завершена.",
            })


rooms = {}


async def handler(websocket):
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
                await websocket.send(json.dumps({"type": "room_created", "room_id": room_id}))

            elif msg_type == "join_room":
                room_id = str(data.get("room_id", "")).strip().upper()
                if room_id not in rooms:
                    await websocket.send(json.dumps({"type": "error", "message": "Комната не найдена"}))
                    continue
                room = rooms[room_id]
                player = await room.add_player(websocket)
                if player is not None:
                    current_room = room
                    current_player = player

            elif msg_type == "make_move":
                if current_room and current_player:
                    await current_room.make_move(current_player, int(data["x"]), int(data["y"]))
                else:
                    await websocket.send(json.dumps({"type": "error", "message": "Вы не в комнате"}))

            elif msg_type == "pass":
                if current_room and current_player:
                    await current_room.pass_turn(current_player)
                else:
                    await websocket.send(json.dumps({"type": "error", "message": "Вы не в комнате"}))

            elif msg_type == "surrender":
                if current_room and current_player:
                    await current_room.handle_surrender(current_player)

            elif msg_type == "chat":
                if current_room and current_player:
                    await current_room.chat(current_player, data.get("text", ""))

    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        if current_room:
            await current_room.remove_player(websocket)
            if len(current_room.players) == 0:
                del rooms[current_room.id]


async def main():
    host = os.environ.get("WS_HOST", "0.0.0.0")
    port = int(os.environ.get("WS_PORT", "8765"))
    async with websockets.serve(handler, host, port):
        print(f"Сервер ГО запущен на ws://{host}:{port}")
        print("Для локальной игры: ws://localhost:8765")
        print("Для игры по сети: ws://<IP-адрес-сервера>:8765")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
    