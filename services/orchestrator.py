from agents.agent1_inputStructuring import intake_agent, build_case_object
from agents.agent5_summarizer import officer_summary, user_feedback


def process_case(raw_text):

    extracted_data = intake_agent(raw_text)

    case = build_case_object(extracted_data, raw_text)

    officer_view = officer_summary(case)

    user_view = user_feedback(case)

    return {
        "officer_dashboard": officer_view,
        "user_message": user_view
    }