from datetime import datetime, timezone
from typing import List
import json

async def evaluate_segment(segment: dict, db) -> List[int]:
    """
    Given a segment and its rules, return list of client IDs that match.
    Static segments are never re-evaluated automatically.
    """
    if segment["type"] == "static":
        # Return current frozen membership
        rows = await db.fetch(
            "SELECT client_id FROM segment_memberships WHERE segment_id = $1",
            segment["id"]
        )
        return [r["client_id"] for r in rows]

    rules = segment["rules"]
    if isinstance(rules, str):
        rules = json.loads(rules)

    query, params = build_query(rules)
    rows = await db.fetch(query, *params)
    return [r["id"] for r in rows]


def build_query(rules: list) -> tuple:
    """
    Builds a SQL query from a list of rules.
    Supported fields: last_transaction_at, total_spent
    Supported ops: days_ago_less_than, days_ago_greater_than,
                   greater_than, less_than, not_null, in_segment
    """
    conditions = ["is_active = TRUE"]
    params = []
    idx = 1

    for rule in rules:
        field = rule["field"] if isinstance(rule, dict) else rule.field
        op = rule["op"] if isinstance(rule, dict) else rule.op
        value = rule["value"] if isinstance(rule, dict) else rule.value

        if op == "days_ago_less_than":
            conditions.append(
                f"{field} >= NOW() - INTERVAL '{int(value)} days'"
            )
        elif op == "days_ago_greater_than":
            conditions.append(
                f"{field} <= NOW() - INTERVAL '{int(value)} days'"
            )
        elif op == "greater_than":
            conditions.append(f"{field} > ${idx}")
            params.append(float(value))
            idx += 1
        elif op == "less_than":
            conditions.append(f"{field} < ${idx}")
            params.append(float(value))
            idx += 1
        elif op == "not_null":
            conditions.append(f"{field} IS NOT NULL")
        elif op == "in_segment":
            # value is a segment_id
            conditions.append(
                f"id IN (SELECT client_id FROM segment_memberships "
                f"WHERE segment_id = {int(value)})"
            )

    where = " AND ".join(conditions)
    query = f"SELECT id FROM clients WHERE {where}"
    return query, params


async def compute_delta(segment_id: int, new_members: List[int], db) -> dict:
    """
    Compare new membership list against current snapshot.
    Returns dict with added and removed client ID lists.
    """
    rows = await db.fetch(
        "SELECT client_id FROM segment_memberships WHERE segment_id = $1",
        segment_id
    )
    current = set(r["client_id"] for r in rows)
    new_set = set(new_members)

    added = list(new_set - current)
    removed = list(current - new_set)
    return {"added": added, "removed": removed}


async def apply_delta(segment_id: int, delta: dict, db):
    """
    Persist the delta: update memberships table and write to delta_log.
    """
    if delta["added"]:
        await db.executemany(
            "INSERT INTO segment_memberships (segment_id, client_id) "
            "VALUES ($1, $2) ON CONFLICT DO NOTHING",
            [(segment_id, cid) for cid in delta["added"]]
        )
        await db.executemany(
            "INSERT INTO delta_log (segment_id, client_id, change_type) "
            "VALUES ($1, $2, 'added')",
            [(segment_id, cid) for cid in delta["added"]]
        )

    if delta["removed"]:
        await db.executemany(
            "DELETE FROM segment_memberships "
            "WHERE segment_id = $1 AND client_id = $2",
            [(segment_id, cid) for cid in delta["removed"]]
        )
        await db.executemany(
            "INSERT INTO delta_log (segment_id, client_id, change_type) "
            "VALUES ($1, $2, 'removed')",
            [(segment_id, cid) for cid in delta["removed"]]
        )