"""
app/memory/agent_logs.py
─────────────────────────
In-memory ring buffer for recent agent execution logs.

Useful for diagnostics and the /review endpoints without hitting the DB.
Bounded to the last N entries (default 1 000) per process.
"""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.utils.helpers import generate_uuid, utcnow
from app.utils.logger import get_logger

logger = get_logger(__name__)


class AgentLogEntry:
    __slots__ = ("id", "agent_name", "case_id", "status", "message", "timestamp", "metadata")

    def __init__(
        self,
        agent_name: str,
        case_id: Optional[str],
        status: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
        timestamp: Optional[datetime] = None,
    ) -> None:
        self.id = generate_uuid()
        self.agent_name = agent_name
        self.case_id = case_id
        self.status = status
        self.message = message
        self.timestamp = timestamp or utcnow()
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "agent_name": self.agent_name,
            "case_id": self.case_id,
            "status": self.status,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }


class AgentLogBuffer:
    """Thread-safe bounded ring buffer for agent execution events."""

    def __init__(self, maxlen: int = 1000) -> None:
        self._buffer: deque[AgentLogEntry] = deque(maxlen=maxlen)
        self._lock = threading.Lock()

    def append(self, entry: AgentLogEntry) -> None:
        with self._lock:
            self._buffer.append(entry)

    def log(
        self,
        agent_name: str,
        status: str,
        message: str,
        case_id: Optional[str] = None,
        **metadata: Any,
    ) -> None:
        entry = AgentLogEntry(
            agent_name=agent_name,
            case_id=case_id,
            status=status,
            message=message,
            metadata=metadata,
        )
        self.append(entry)

    def recent(self, n: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            entries = list(self._buffer)[-n:]
        return [e.to_dict() for e in reversed(entries)]

    def by_case(self, case_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            matching = [e for e in self._buffer if e.case_id == case_id]
        return [e.to_dict() for e in matching]

    def clear(self) -> None:
        with self._lock:
            self._buffer.clear()

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._buffer)


# ── Process-level singleton ───────────────────────────────────────────────────
agent_log_buffer = AgentLogBuffer()
