"""WHAT we ask a lead and WHICH fields make a lead (issue #3: lead questions and fields)."""

# A lead is only saved when the business type and core buying details are known.
REQUIRED_FIELDS = ["business_type", "need", "budget", "timeline"]
OPTIONAL_FIELDS = ["name", "company", "contact"]

# Asked by the code itself when the model forgets a required field.
FOLLOW_UP_QUESTIONS = {
    "business_type": "What type of business do you run?",
    "need": "What are you looking for help with?",
    "budget": "Roughly what budget do you have in mind?",
    "timeline": "When would you like to get started?",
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
