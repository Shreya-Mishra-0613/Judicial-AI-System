import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import re

from services.llm import ask_llm
from schemas.caseSchema import CaseObject, ExtractedElements, Element


def intake_agent(raw_text):

    prompt = f"""
Extract structured legal information from the complaint.

Return ONLY valid JSON.

Fields required:

accused
victim
statute_section

act
act_confidence

intent
intent_confidence

causation
causation_confidence

evidence_list

timeline_description
timeline_score

Complaint:
{raw_text}
"""

    response = ask_llm(prompt)

    clean_response = response
    if "```" in clean_response:
        match = re.search(r"```(?:json)?(.*?)```", clean_response, re.DOTALL)
        if match:
            clean_response = match.group(1)

    data = json.loads(clean_response.strip())

    return data

def build_case_object(data, raw_text):

    elements = ExtractedElements(
        act=Element(
            value=data.get("act"),
            confidence=data.get("act_confidence", 0)
        ),
        intent=Element(
            value=data.get("intent"),
            confidence=data.get("intent_confidence", 0)
        ),
        causation=Element(
            value=data.get("causation"),
            confidence=data.get("causation_confidence", 0)
        )
    )

    case = CaseObject(
        case_id="TEMP001",
        raw_text=raw_text,

        statute_section=data.get("statute_section"),
        accused=data.get("accused"),
        victim=data.get("victim"),

        extracted_elements=elements,

        evidence=data.get("evidence_list", []),
        evidence_count=len(data.get("evidence_list", [])),

        timeline_description=data.get("timeline_description"),
        timeline_score=data.get("timeline_score", 0)
    )

    return case