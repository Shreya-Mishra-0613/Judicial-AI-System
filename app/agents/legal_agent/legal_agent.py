"""
app/agents/legal_agent/legal_agent.py
──────────────────────────────────────
Legal Intelligence Agent.

Pipeline
--------
1. Receive NormalizedCase from Intake Agent
2. Run rule engine → legal element detection
3. Search knowledge base for precedents
4. Run ML engine → composite risk score
5. Build LegalAnalysisResult
"""

from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

from app.agents.base_agent import BaseAgent
from app.agents.legal_agent.knowledge_base import KnowledgeBase
from app.agents.legal_agent.ml_engine import MLEngine
from app.agents.legal_agent.retrieval_engine import RetrievalEngine
from app.agents.legal_agent.rule_engine import RuleEngine
from app.schemas.agent_response_schema import AgentRequest
from app.utils.helpers import clamp


class LegalAgent(BaseAgent):
    name = "legal_intelligence_agent"

    def __init__(self) -> None:
        super().__init__()
        self._rule_engine = RuleEngine()
        self._ml_engine = MLEngine()
        self._knowledge_base = KnowledgeBase()
        self._retrieval = RetrievalEngine()
        self._seed_retrieval_index()

    def _seed_retrieval_index(self) -> None:
        """Pre-populate the retrieval index with seed precedents."""
        precedents = self._knowledge_base.all_precedents()
        texts = [f"{p.title}. {p.summary}" for p in precedents]
        metadata = [
            {"id": p.id, "title": p.title, "citation": p.citation or ""}
            for p in precedents
        ]
        self._retrieval.index_texts(texts, metadata)

    async def _execute(
        self, request: AgentRequest
    ) -> Tuple[Dict[str, Any], float, List[str]]:
        warnings: list[str] = []

        payload = request.input_payload
        case_id: str = payload["case_id"]
        text: str = payload["normalized_text"]
        citations: list[str] = payload.get("citations", [])

        # ── 1. Rule engine ────────────────────────────────────────────────────
        rule_matches, rule_warnings = self._rule_engine.evaluate(text)
        warnings.extend(rule_warnings)
        rule_dicts = self._rule_engine.to_dict(rule_matches)

        # ── 2. Precedent retrieval ────────────────────────────────────────────
        active_elements = [
            m["element"] for m in rule_dicts if m["score"] > 0.05
        ]
        kb_precedents = self._knowledge_base.search_by_elements(active_elements, top_k=3)
        vector_precedents = self._retrieval.query(text[:1000], top_k=3)

        # Merge and deduplicate
        seen_ids: Set[str] = set()
        all_precedents: list[dict[str, Any]] = []
        for p in kb_precedents + vector_precedents:
            pid = p.get("id", "")
            if pid not in seen_ids:
                seen_ids.add(pid)
                all_precedents.append(p)

        if not all_precedents:
            warnings.append("No relevant precedents found for detected legal elements.")

        # ── 3. ML risk scoring ────────────────────────────────────────────────
        ml_result = self._ml_engine.score(text, rule_dicts)
        composite_risk = ml_result["composite_risk_score"]
        risk_level = ml_result["risk_level"]

        # ── 4. Build recommendations ──────────────────────────────────────────
        recommendations: list[str] = []
        if composite_risk >= 0.75:
            recommendations.append("Escalate to senior legal counsel immediately.")
        if risk_level in ("high", "critical"):
            recommendations.append("Perform full document review before proceeding.")
        if not citations:
            recommendations.append("No legal citations detected — ensure case is properly documented.")
        for prec in all_precedents[:2]:
            recommendations.append(
                f"Review precedent: {prec.get('title', 'Unknown')} ({prec.get('citation', 'n/a')})"
            )

        # ── 5. Confidence ─────────────────────────────────────────────────────
        rule_confidences = [m["confidence"] for m in rule_dicts]
        avg_rule_conf = sum(rule_confidences) / max(len(rule_confidences), 1)
        confidence = clamp((avg_rule_conf + ml_result["ml_confidence"]) / 2)

        output = {
            "case_id": case_id,
            "legal_elements": rule_dicts,
            "rule_matches": [
                {"element": m.element, "triggered": m.rule_triggered}
                for m in rule_matches
                if m.score > 0
            ],
            "precedent_matches": all_precedents,
            "composite_risk_score": composite_risk,
            "risk_level": risk_level,
            "ml_signals": ml_result.get("signals", {}),
            "recommendations": recommendations,
            "confidence": round(confidence, 4),
        }

        self.logger.info(
            "legal_analysis_complete",
            case_id=case_id,
            risk_level=risk_level,
            composite_risk=composite_risk,
            precedents_found=len(all_precedents),
        )

        return output, confidence, warnings
