"""
app/agents/orchestrator/agent_protocol.py
──────────────────────────────────────────
Typed message builder helpers for inter-agent communication.
Ensures every request and response conforms to the shared protocol schema.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.schemas.agent_response_schema import AgentRequest, AgentResponse
from app.utils.helpers import generate_uuid, utcnow


def build_request(
    agent_name: str,
    payload: Dict[str, Any],
    context: Optional[Dict[str, Any]] = None,
    request_id: Optional[str] = None,
) -> AgentRequest:
    """
    Construct a validated AgentRequest.

    Parameters
    ----------
    agent_name:
        Target agent identifier (e.g. 'intake_agent').
    payload:
        Input data for the agent.
    context:
        Optional ambient context (trace IDs, session metadata).
    request_id:
        Optional override; generated if not supplied.
    """
    return AgentRequest(
        request_id=request_id or generate_uuid(),
        agent_name=agent_name,
        input_payload=payload,
        context=context or {},
        timestamp=utcnow(),
    )


def is_success(response: AgentResponse) -> bool:
    """Return True if the response indicates successful execution."""
    return response.status == "success" and response.error is None


def merge_warnings(*responses: AgentResponse) -> List[str]:
    """Collect all warnings from multiple agent responses."""
    warnings: List[str] = []
    for resp in responses:
        warnings.extend(resp.warnings)
    return warnings


def extract_payload(response: AgentResponse, key: str, default: Any = None) -> Any:
    """Safely extract a key from an agent response payload."""
    return response.output_payload.get(key, default)
