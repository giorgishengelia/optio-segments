from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from .database import get_db, get_pool
from .evaluator import evaluate_segment, compute_delta, apply_delta
from .models import SimulateTransactionRequest, SimulateTimeRequest, SimulateFieldUpdateRequest
from .notifier import manager, campaign_consumer
import json

@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    yield

app = FastAPI(title="Optio Segments API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── helpers ───────────────────────────────────────────────────────────────────

async def evaluate_all_dynamic(db) -> dict:
    segments = await db.fetch(
        "SELECT * FROM segments WHERE type = 'dynamic' ORDER BY id"
    )
    dep_rows = await db.fetch("SELECT * FROM segment_dependencies")
    dependents = {}
    for row in dep_rows:
        parent = row["parent_segment_id"]
        child = row["child_segment_id"]
        dependents.setdefault(parent, []).append(child)

    all_deltas = {}
    visited = set()

    async def eval_segment_cascade(seg_id: int):
        if seg_id in visited:
            return
        visited.add(seg_id)

        seg = await db.fetchrow("SELECT * FROM segments WHERE id = $1", seg_id)
        if not seg or seg["type"] == "static":
            return

        seg = dict(seg)
        seg["rules"] = json.loads(seg["rules"]) if isinstance(seg["rules"], str) else seg["rules"]

        new_members = await evaluate_segment(seg, db)
        delta = await compute_delta(seg_id, new_members, db)

        if delta["added"] or delta["removed"]:
            await apply_delta(seg_id, delta, db)
            all_deltas[seg_id] = delta

            # Notify campaign consumer
            await campaign_consumer.process_delta(seg_id, delta, db)

            # Broadcast to UI via WebSocket
            await manager.broadcast({
                "type": "segment_delta",
                "segment_id": seg_id,
                "delta": delta
            })

            # Cascade
            for child_id in dependents.get(seg_id, []):
                await eval_segment_cascade(child_id)

    for seg in segments:
        await eval_segment_cascade(seg["id"])

    return all_deltas


# ── WebSocket ─────────────────────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Send current segment counts immediately on connect
        pool = await get_pool()
        async with pool.acquire() as db:
            rows = await db.fetch(
                """SELECT s.id, s.name, s.type,
                          COUNT(sm.client_id) as member_count
                   FROM segments s
                   LEFT JOIN segment_memberships sm ON s.id = sm.segment_id
                   GROUP BY s.id ORDER BY s.id"""
            )
            await websocket.send_text(json.dumps({
                "type": "initial_state",
                "segments": [dict(r) for r in rows]
            }, default=str))

        # Keep connection alive
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ── basic endpoints ───────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "connections": len(manager.active_connections)}

@app.get("/segments")
async def list_segments(db=Depends(get_db)):
    rows = await db.fetch(
        """SELECT s.*, COUNT(sm.client_id) as member_count
           FROM segments s
           LEFT JOIN segment_memberships sm ON s.id = sm.segment_id
           GROUP BY s.id ORDER BY s.id"""
    )
    return [dict(r) for r in rows]

@app.get("/segments/{segment_id}")
async def get_segment(segment_id: int, db=Depends(get_db)):
    row = await db.fetchrow(
        """SELECT s.*, COUNT(sm.client_id) as member_count
           FROM segments s
           LEFT JOIN segment_memberships sm ON s.id = sm.segment_id
           WHERE s.id = $1
           GROUP BY s.id""",
        segment_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Segment not found")
    return dict(row)

@app.get("/segments/{segment_id}/members")
async def get_members(segment_id: int, db=Depends(get_db)):
    rows = await db.fetch(
        """SELECT c.* FROM clients c
           JOIN segment_memberships sm ON c.id = sm.client_id
           WHERE sm.segment_id = $1 ORDER BY c.id""",
        segment_id
    )
    return [dict(r) for r in rows]

@app.post("/segments/{segment_id}/evaluate")
async def evaluate(segment_id: int, db=Depends(get_db)):
    segment = await db.fetchrow("SELECT * FROM segments WHERE id = $1", segment_id)
    if not segment:
        raise HTTPException(status_code=404, detail="Segment not found")

    segment = dict(segment)
    segment["rules"] = json.loads(segment["rules"]) if isinstance(segment["rules"], str) else segment["rules"]

    new_members = await evaluate_segment(segment, db)
    delta = await compute_delta(segment_id, new_members, db)
    await apply_delta(segment_id, delta, db)

    if delta["added"] or delta["removed"]:
        await campaign_consumer.process_delta(segment_id, delta, db)
        await manager.broadcast({
            "type": "segment_delta",
            "segment_id": segment_id,
            "delta": delta
        })

    return {
        "segment_id": segment_id,
        "total_members": len(new_members),
        "delta": delta
    }

@app.get("/segments/{segment_id}/delta")
async def get_delta_log(segment_id: int, db=Depends(get_db)):
    rows = await db.fetch(
        """SELECT dl.*, c.name, c.email
           FROM delta_log dl
           JOIN clients c ON c.id = dl.client_id
           WHERE dl.segment_id = $1
           ORDER BY dl.changed_at DESC LIMIT 100""",
        segment_id
    )
    return [dict(r) for r in rows]

@app.get("/clients")
async def list_clients(db=Depends(get_db)):
    rows = await db.fetch("SELECT * FROM clients ORDER BY id")
    return [dict(r) for r in rows]

@app.get("/clients/{client_id}")
async def get_client(client_id: int, db=Depends(get_db)):
    row = await db.fetchrow("SELECT * FROM clients WHERE id = $1", client_id)
    if not row:
        raise HTTPException(status_code=404, detail="Client not found")
    return dict(row)

@app.get("/campaign/log")
async def get_campaign_log():
    """Returns the campaign consumer action log."""
    return {"actions": campaign_consumer.log[-50:]}

@app.post("/segments/{segment_id}/freeze")
async def freeze_segment(segment_id: int, db=Depends(get_db)):
    seg = await db.fetchrow("SELECT * FROM segments WHERE id = $1", segment_id)
    if not seg:
        raise HTTPException(status_code=404, detail="Segment not found")
    if seg["type"] != "static":
        raise HTTPException(status_code=400, detail="Only static segments can be frozen")
    await db.execute("UPDATE segments SET frozen_at = NOW() WHERE id = $1", segment_id)
    count = await db.fetchval(
        "SELECT COUNT(*) FROM segment_memberships WHERE segment_id = $1", segment_id
    )
    return {"segment_id": segment_id, "frozen_at": "now", "member_count": count}

@app.post("/segments/{segment_id}/refresh")
async def refresh_static_segment(segment_id: int, db=Depends(get_db)):
    seg = await db.fetchrow("SELECT * FROM segments WHERE id = $1", segment_id)
    if not seg:
        raise HTTPException(status_code=404, detail="Segment not found")
    if seg["type"] != "static":
        raise HTTPException(status_code=400, detail="Only static segments support manual refresh")
    new_member_ids = await db.fetch(
        "SELECT id FROM clients WHERE is_active = TRUE ORDER BY id"
    )
    new_members = [r["id"] for r in new_member_ids]
    delta = await compute_delta(segment_id, new_members, db)
    await apply_delta(segment_id, delta, db)
    await db.execute("UPDATE segments SET frozen_at = NOW() WHERE id = $1", segment_id)
    await manager.broadcast({
        "type": "segment_delta",
        "segment_id": segment_id,
        "delta": delta
    })
    return {"segment_id": segment_id, "total_members": len(new_members), "delta": delta}


# ── simulation endpoints ──────────────────────────────────────────────────────

@app.post("/simulate/transaction")
async def simulate_transaction(req: SimulateTransactionRequest, db=Depends(get_db)):
    client = await db.fetchrow("SELECT * FROM clients WHERE id = $1", req.client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    await db.execute(
        "INSERT INTO transactions (client_id, amount) VALUES ($1, $2)",
        req.client_id, req.amount
    )
    await db.execute(
        """UPDATE clients SET
             last_transaction_at = NOW(),
             total_spent = total_spent + $1
           WHERE id = $2""",
        req.amount, req.client_id
    )
    all_deltas = await evaluate_all_dynamic(db)
    return {
        "event": "transaction_added",
        "client_id": req.client_id,
        "amount": req.amount,
        "segment_deltas": all_deltas
    }

@app.post("/simulate/time")
async def simulate_time(req: SimulateTimeRequest, db=Depends(get_db)):
    await db.execute(
        "UPDATE clients SET last_transaction_at = last_transaction_at - $1 * INTERVAL '1 day'",
        req.days
    )
    await db.execute(
        "UPDATE transactions SET created_at = created_at - $1 * INTERVAL '1 day'",
        req.days
    )
    all_deltas = await evaluate_all_dynamic(db)
    return {
        "event": "time_advanced",
        "days_advanced": req.days,
        "segment_deltas": all_deltas
    }

@app.post("/simulate/field-update")
async def simulate_field_update(req: SimulateFieldUpdateRequest, db=Depends(get_db)):
    allowed_fields = {"total_spent", "is_active"}
    if req.field not in allowed_fields:
        raise HTTPException(status_code=400, detail=f"Field must be one of: {allowed_fields}")
    await db.execute(
        f"UPDATE clients SET {req.field} = $1 WHERE id = $2",
        req.value, req.client_id
    )
    all_deltas = await evaluate_all_dynamic(db)
    return {
        "event": "field_updated",
        "client_id": req.client_id,
        "field": req.field,
        "new_value": req.value,
        "segment_deltas": all_deltas
    }

@app.post("/simulate/bulk")
async def simulate_bulk(db=Depends(get_db)):
    clients = await db.fetch("SELECT id FROM clients ORDER BY id")
    chunk_size = 5
    chunks = [clients[i:i+chunk_size] for i in range(0, len(clients), chunk_size)]
    processed = 0
    for chunk in chunks:
        for client in chunk:
            await db.execute(
                "UPDATE clients SET total_spent = total_spent + 10 WHERE id = $1",
                client["id"]
            )
        processed += len(chunk)
    all_deltas = await evaluate_all_dynamic(db)
    return {
        "event": "bulk_import",
        "total_clients_updated": processed,
        "chunks_processed": len(chunks),
        "chunk_size": chunk_size,
        "segment_deltas": all_deltas
    }