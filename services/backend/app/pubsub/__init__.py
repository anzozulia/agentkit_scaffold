"""In-process pub/sub primitive (D-21 + D-25). Single-worker uvicorn dependency
(BEND-07 / Pitfall #3); swappable to Redis pub/sub via the same interface for
commercial forks (ARCHITECTURE §11 Pattern 4)."""
from __future__ import annotations
