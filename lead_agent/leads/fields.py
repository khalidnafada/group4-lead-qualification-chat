"""WHAT we ask a lead and WHICH fields make a lead (issue #3: lead questions and fields)."""

# A lead is only saved when all of these are known.
REQUIRED_FIELDS = ["name", "need", "budget", "timeline"]
OPTIONAL_FIELDS = ["company", "contact"]

# Asked by the code itself when the model forgets a required field.
FOLLOW_UP_QUESTIONS = {
    "name": "May I have your name, please?",
    "need": "What are you looking for help with?",
    "budget": "Roughly what budget do you have in mind?",
    "timeline": "When would you like to buy?",
}

TIMELINE_URGENCY_VALUES = ["within_1_month", "within_3_months", "later", "unclear"]
BUDGET_CLARITY_VALUES = ["clear_amount", "rough_range", "not_given"]

# Scoring (max 10): urgency + budget clarity + how clearly the need is described.
URGENCY_POINTS = {"within_1_month": 4, "within_3_months": 3, "later": 1, "unclear": 0}
BUDGET_POINTS = {"clear_amount": 4, "rough_range": 2, "not_given": 0}
DETAILED_NEED_MIN_CHARS = 20  # a need at least this long earns 2 points, otherwise 1

# Words a small model often writes when it has no real value.
PLACEHOLDERS = {"", "unknown", "n/a", "na", "none", "null", "not provided", "not given",
                "not specified", "unspecified", "tbd", "-"}
