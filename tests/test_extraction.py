from lead_agent.leads.extraction import (HANDOFF_MARKER, LEAD_MARKER, compute_score,
                                         find_marker_json, validate_lead, visible_text)
from tests.fakes import lead_line

USER_TEXT = ("Hi I'm Sara from Acme, a retail shop. We need a CRM. Budget $5000. "
             "sara@acme.com")
GOOD = {"business_type": "retail shop", "name": "Sara", "company": "Acme",
        "contact": "sara@acme.com",
        "need": "a CRM", "budget": "$5000", "timeline": "next month",
        "timeline_urgency": "within_1_month", "budget_clarity": "clear_amount",
        "summary": "x"}


def test_marker_json_is_found_after_text():
    found = find_marker_json("Thanks!\n" + lead_line(), LEAD_MARKER)
    assert found["name"] == "Sara"


def test_marker_json_survives_code_fences_and_trailing_text():
    text = "Thanks!\n```json\nLEAD_JSON: {\"name\": \"Sara\"}\n```\nBye"
    assert find_marker_json(text, LEAD_MARKER) == {"name": "Sara"}


def test_broken_or_missing_json_gives_none():
    assert find_marker_json("no marker here", LEAD_MARKER) is None
    assert find_marker_json("LEAD_JSON: not json", LEAD_MARKER) is None
    assert find_marker_json('LEAD_JSON: {"name": "Sara"', LEAD_MARKER) is None
    assert find_marker_json("LEAD_JSON: [1, 2]", LEAD_MARKER) is None


def test_visible_text_hides_markers_and_dangling_fences():
    assert visible_text("Thanks Sara!\n" + lead_line()) == "Thanks Sara!"
    assert visible_text("Hello\n```json\n" + HANDOFF_MARKER + ' {"a": 1}\n```') == "Hello"
    assert visible_text("Just a normal reply.") == "Just a normal reply."


def test_complete_lead_is_accepted():
    clean, missing = validate_lead(GOOD, USER_TEXT)
    assert missing == [] and clean["name"] == "Sara"


def test_missing_and_placeholder_values_are_reported():
    _, missing = validate_lead({**GOOD, "budget": ""}, USER_TEXT)
    assert missing == ["budget"]
    _, missing = validate_lead({**GOOD, "timeline": "unknown", "budget": "N/A"}, USER_TEXT)
    assert missing == ["budget", "timeline"]


def test_template_placeholders_copied_from_the_prompt_are_rejected():
    _, missing = validate_lead({**GOOD, "budget": "<their budget>", "need": "<what they need>"},
                               USER_TEXT)
    assert missing == ["need", "budget"]


def test_invented_business_type_is_rejected():
    _, missing = validate_lead({**GOOD, "business_type": "medical clinic"}, USER_TEXT)
    assert missing == ["business_type"]


def test_invalid_enum_values_fall_back_to_safe_defaults():
    clean, _ = validate_lead({**GOOD, "timeline_urgency": "asap", "budget_clarity": "huge"},
                             USER_TEXT)
    assert clean["timeline_urgency"] == "unclear" and clean["budget_clarity"] == "not_given"


def test_garbage_input_does_not_crash():
    _, missing = validate_lead("not a dict", USER_TEXT)
    assert missing == ["business_type", "need", "budget", "timeline"]


def test_score_is_between_1_and_10():
    assert compute_score("within_1_month", "clear_amount", "x" * 30) == 10
    assert compute_score("unclear", "not_given", "hi") == 1
    assert compute_score("within_3_months", "rough_range", "x" * 30) == 7
