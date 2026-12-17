import asyncio
import json
import os
import sys
import websockets


async def check():
    url = os.environ.get("HEALTHCHECK_URL", "ws://localhost:8765")
    try:
        async with websockets.connect(url, open_timeout=3) as ws:
            await ws.send(json.dumps({"type": "create_room"}))
            for _ in range(2):
                raw = await asyncio.wait_for(ws.recv(), timeout=3)
                data = json.loads(raw)
                if data.get("type") == "room_created":
                    return 0
    except Exception as exc:
        print("Healthcheck failed:", exc)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(check()))
    