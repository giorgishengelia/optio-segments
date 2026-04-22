import asyncio
import json
from typing import Set
from fastapi import WebSocket

class ConnectionManager:
    """Manages all active WebSocket connections."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)

    async def broadcast(self, message: dict):
        """Send a message to all connected UI clients."""
        if not self.active_connections:
            return
        data = json.dumps(message, default=str)
        dead = set()
        for ws in self.active_connections:
            try:
                await ws.send_text(data)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.active_connections.discard(ws)


manager = ConnectionManager()


class CampaignConsumer:
    """
    Background consumer that reacts to segment deltas.
    Simulates what a real campaign system would do.
    """

    def __init__(self):
        self.log: list = []

    async def process_delta(self, segment_id: int, delta: dict, db):
        """React to a segment delta — log actions for new/removed members."""
        if not delta["added"] and not delta["removed"]:
            return

        # Fetch segment name
        seg = await db.fetchrow(
            "SELECT name FROM segments WHERE id = $1", segment_id
        )
        seg_name = seg["name"] if seg else f"Segment {segment_id}"

        actions = []

        for client_id in delta["added"]:
            client = await db.fetchrow(
                "SELECT name, email FROM clients WHERE id = $1", client_id
            )
            if client:
                action = {
                    "type": "send_welcome",
                    "segment": seg_name,
                    "client_id": client_id,
                    "client_name": client["name"],
                    "message": f"კლიენტს {client['name']}-ს ვუგზავნით მისასალმებელ შეტყობინებას"
                }
                self.log.append(action)
                actions.append(action)

        for client_id in delta["removed"]:
            client = await db.fetchrow(
                "SELECT name, email FROM clients WHERE id = $1", client_id
            )
            if client:
                action = {
                    "type": "send_exit",
                    "segment": seg_name,
                    "client_id": client_id,
                    "client_name": client["name"],
                    "message": f"კლიენტი {client['name']} სეგმენტიდან გავიდა — კამპანია პაუზაშია"
                }
                self.log.append(action)
                actions.append(action)

        # Keep log to last 200 entries
        if len(self.log) > 200:
            self.log = self.log[-200:]

        return actions


campaign_consumer = CampaignConsumer()