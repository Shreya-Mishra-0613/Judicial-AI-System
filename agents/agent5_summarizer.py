def officer_summary(case):

    summary = {
        "case_id": case.case_id,

        "statute_section": case.statute_section,

        "elements_detected": {
            "act": case.extracted_elements.act.value,
            "intent": case.extracted_elements.intent.value,
            "causation": case.extracted_elements.causation.value
        },

        "element_confidence": {
            "act": case.extracted_elements.act.confidence,
            "intent": case.extracted_elements.intent.confidence,
            "causation": case.extracted_elements.causation.confidence
        },

        "evidence_count": case.evidence_count,

        "timeline_score": case.timeline_score
    }

    return summary

def user_feedback(case):

    issues = []

    if case.extracted_elements.intent.confidence < 0.5:
        issues.append("Intent description may require clarification.")

    if case.evidence_count == 0:
        issues.append("No supporting evidence was mentioned.")

    if case.timeline_score < 0.4:
        issues.append("Timeline description may be unclear.")

    if len(issues) == 0:

        return (
            "Your filing has been successfully received. "
            "It will be reviewed by the appropriate authority."
        )

    message = "Your filing may require clarification regarding:\n\n"

    for issue in issues:
        message += f"• {issue}\n"

    message += "\nPlease review and update your submission if necessary."

    return message