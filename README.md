# Optio SFE — Segment Delta System

## Quick Start

**Prerequisites:** Docker Desktop

```bash
git clone <your-repo-url>
cd optio-segments
docker compose up --build
```

- Frontend: http://localhost:3000
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs

That's it. No local Python or Node installation required.

---

## What This System Does

A segment management system where clients are grouped by business rules. The core
challenge is not just "who is in a segment now" but detecting exactly who joined
and who left (the **delta**) and propagating that information to interested parties
in real time.

### Segment types
- **Dynamic** — membership updates automatically as client data changes
- **Static (frozen)** — membership is fixed at creation time and only changes
  on explicit manual refresh

### The delta problem
When a client makes a transaction, their segment membership may change. Other
systems (campaigns, analytics) need to know not just the new state, but
specifically who was added and who was removed. Re-running a query tells you
the current state — it does not tell you the delta. This system tracks both.

---

## Architecture

[Data Change Event]

│

▼

[Debounce / Batch Layer]          ← chunks large imports, avoids 500 individual signals

│

▼

[Segment Evaluator]               ← re-runs filter rules per dynamic segment

│

▼

[Delta Calculator]                ← diffs new membership against stored snapshot

│

├──→ [segment_memberships] ← PostgreSQL snapshot updated

├──→ [delta_log]           ← permanent audit trail

│

├──→ [UI Push]             ← WebSocket broadcast to all connected clients

├──→ [Campaign Consumer]   ← background process reacts to added/removed

└──→ [Dependent Segments]  ← cascade: if A changed, re-evaluate B which filters by A

### Cascade logic
Segment B can use Segment A as a filter. When A's membership changes, the system
detects this dependency via the `segment_dependencies` table and automatically
re-evaluates B, computing B's own delta. Cycle detection prevents infinite loops.

### Static segment guard
Static segments are skipped entirely during automatic re-evaluation. Their
membership only changes when a user explicitly calls the manual refresh endpoint.

### Batch processing
Bulk imports are processed in chunks of 5. A single evaluate-all pass runs after
all chunks complete — not once per client — so 50K changes produce one
re-evaluation, not 50K.

---

## Architectural Decisions

### Why FastAPI + PostgreSQL + Redis?

| Choice | Rationale | Trade-off considered |
|--------|-----------|----------------------|
| FastAPI | Async-native, built-in WebSocket support, fast to build | NestJS would mirror Optio's stack closer |
| PostgreSQL | JSONB for flexible rule storage, strong consistency for snapshots | Elasticsearch would allow richer querying but adds complexity |
| Redis | Queue + pub/sub in one service, lightweight | RabbitMQ gives better durability guarantees for production |
| WebSockets | Real-time push without polling | SSE would be simpler but one-directional |

### Why snapshot diffing instead of event sourcing?
The simplest correct approach. Every evaluation stores the full current membership.
Delta = new snapshot minus old snapshot. This means any evaluation is idempotent —
running it twice produces no phantom deltas. A pure event-sourcing approach would
be faster at scale but significantly more complex to implement correctly.

### Why in-memory campaign log?
The campaign consumer is a demonstration of the consumer pattern — showing that
a background process can react to deltas with specific actions. In production this
would be a persistent queue worker. The in-memory log keeps the demo self-contained
without requiring a separate message broker service.

---

## Segments (Seed Data)

| # | Name | Type | Rule |
|---|------|------|------|
| 1 | აქტიური მყიდველები | Dynamic | last transaction < 30 days ago |
| 2 | VIP კლიენტები | Dynamic | total spent > 5000₾ AND last transaction < 60 days ago |
| 3 | რისკ-ჯგუფი | Dynamic | last transaction > 90 days ago (depends on segment 1 for cascade demo) |
| 4 | მარტის კამპანია | Static | frozen snapshot — manual refresh only |

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/segments` | List all segments with member counts |
| GET | `/segments/{id}/members` | List current members |
| GET | `/segments/{id}/delta` | Delta history log |
| POST | `/segments/{id}/evaluate` | Manually trigger evaluation |
| POST | `/segments/{id}/refresh` | Manual refresh (static only) |
| POST | `/simulate/transaction` | Add transaction, re-evaluate all |
| POST | `/simulate/time` | Advance time N days, re-evaluate all |
| POST | `/simulate/field-update` | Update client field, re-evaluate all |
| POST | `/simulate/bulk` | Bulk update all clients in chunks |
| GET | `/campaign/log` | Campaign consumer action log |
| WS | `/ws` | WebSocket — real-time delta events |

Full interactive docs at `http://localhost:8000/docs`

---

## Acceptance Criteria Checklist

- [x] 3 dynamic segments with different rules + 1 static segment
- [x] One dynamic segment uses another segment as a filter (cascade)
- [x] Delta calculated — exactly who was added and who was removed
- [x] Signal reaches 2 consumer types — WebSocket UI push + campaign background worker
- [x] Cascading updates — segment dependency triggers re-evaluation of dependent segment
- [x] Static segment is immutable — data changes do not affect its membership
- [x] Static segment refreshes only on explicit manual request
- [x] Bulk changes processed in chunks — 20 clients in 4 chunks of 5
- [x] Simulation UI — transaction, time passage, field update, bulk import

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React + Vite, served via nginx |
| Backend | Python 3.11, FastAPI |
| Database | PostgreSQL 15 |
| Cache / Queue | Redis 7 |
| Real-time | WebSockets (FastAPI native) |
| Container | Docker Compose |
