import asyncio
import json
import os
import websockets

WS_URL = os.environ.get("E2E_WS_URL", "ws://localhost:8765")


async def recv_until(ws, expected_type, timeout=5):
    while True:
        raw = await asyncio.wait_for(ws.recv(), timeout=timeout)
        data = json.loads(raw)
        if data.get("type") == expected_type:
            return data


async def flow():
    async with websockets.connect(WS_URL) as ws1, websockets.connect(WS_URL) as ws2:
        await ws1.send(json.dumps({"type": "create_room"}))
        created = await recv_until(ws1, "room_created")
        room_id = created["room_id"]

        await ws2.send(json.dumps({"type": "join_room", "room_id": room_id}))
        await recv_until(ws2, "joined")
        await recv_until(ws1, "game_started")
        await recv_until(ws2, "game_started")

        await ws1.send(json.dumps({"type": "make_move", "x": 3, "y": 3}))
        await recv_until(ws1, "board_update")
        await recv_until(ws2, "board_update")

        await ws2.send(json.dumps({"type": "pass"}))
        await recv_until(ws1, "board_update")
        await recv_until(ws2, "board_update")

        await ws1.send(json.dumps({"type": "pass"}))
        over1 = await recv_until(ws1, "game_over")
        over2 = await recv_until(ws2, "game_over")
        assert "black_score" in over1 and "white_score" in over1
        assert "black_score" in over2 and "white_score" in over2
        assert False, "Имитация сбоя E2E для демонстрации остановки пайплайна"


def test_full_game_flow():
    asyncio.run(flow())
