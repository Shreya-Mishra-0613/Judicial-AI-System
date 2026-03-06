"""
app/agents/base_agent.py
────────────────────────
Abstract base class all agents must inherit from.
Provides:
  - lifecycle hooks (pre/post execute)
  - execution timing
  - standardised logging
  - error wrapping into AgentResponse
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, List, Tuple

from app.schemas.agent_response_schema import AgentRequest, AgentResponse
from app.utils.logger import get_logger


class AgentError(Exception):
    """Raised when an agent encounters an unrecoverable error."""


class BaseAgent(ABC):
    """
    Abstract base for all pipeline agents.

    Subclasses must implement `_execute`.
    """

    name: str = "base_agent"

    def __init__(self) -> None:
        self.logger = get_logger(f"agent.{self.name}")

    # ── Public API ────────────────────────────────────────────────────────────

    async def run(self, request: AgentRequest) -> AgentResponse:
        """
        Public entry point.  Wraps `_execute` with timing, logging, and
        error handling.
        """
        self.logger.info(
            "agent_start",
            request_id=request.request_id,
            agent=self.name,
        )
        t0 = time.perf_counter()

        try:
            await self._pre_execute(request)
            output, confidence, warnings = await self._execute(request)
            elapsed_ms = (time.perf_counter() - t0) * 1000

            self.logger.info(
                "agent_success",
                request_id=request.request_id,
                agent=self.name,
                elapsed_ms=round(elapsed_ms, 2),
                confidence=confidence,
            )

            response = AgentResponse(
                request_id=request.request_id,
                agent_name=self.name,
                output_payload=output,
                confidence_score=confidence,
                warnings=warnings,
                execution_time_ms=elapsed_ms,
                status="success",
            )
            await self._post_execute(request, response)
            return response

        except Exception as exc:
            elapsed_ms = (time.perf_counter() - t0) * 1000
            self.logger.exception(
                "agent_failure",
                request_id=request.request_id,
                agent=self.name,
                error=str(exc),
                elapsed_ms=round(elapsed_ms, 2),
            )
            return AgentResponse(
                request_id=request.request_id,
                agent_name=self.name,
                output_payload={},
                confidence_score=0.0,
                warnings=[],
                execution_time_ms=elapsed_ms,
                status="failure",
                error=str(exc),
            )

    # ── Abstract method ───────────────────────────────────────────────────────

    @abstractmethod
    async def _execute(
        self, request: AgentRequest
    ) -> Tuple[dict, float, List[str]]:
        """
        Core agent logic.

        Returns
        -------
        tuple[output_payload, confidence_score, warnings]
        """

    # ── Optional lifecycle hooks ──────────────────────────────────────────────

    async def _pre_execute(self, request: AgentRequest) -> None:
        """Hook called before _execute.  Override for setup logic."""

    async def _post_execute(
        self, request: AgentRequest, response: AgentResponse
    ) -> None:
        """Hook called after successful _execute.  Override for cleanup."""
