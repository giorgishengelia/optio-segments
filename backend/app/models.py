from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

class Client(BaseModel):
    id: int
    name: str
    email: str
    total_spent: float
    last_transaction_at: Optional[datetime]
    is_active: bool

class SegmentRule(BaseModel):
    field: str
    op: str
    value: Any

class Segment(BaseModel):
    id: int
    name: str
    type: str
    rules: List[SegmentRule]
    created_at: datetime
    frozen_at: Optional[datetime]

class DeltaResult(BaseModel):
    segment_id: int
    added: List[int]
    removed: List[int]

class SimulateTransactionRequest(BaseModel):
    client_id: int
    amount: float

class SimulateTimeRequest(BaseModel):
    days: int

class SimulateFieldUpdateRequest(BaseModel):
    client_id: int
    field: str
    value: Any