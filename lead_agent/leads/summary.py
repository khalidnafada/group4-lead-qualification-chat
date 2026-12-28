"""The structured lead summary a human follows up on (issue #3: summary display data)."""
from dataclasses import asdict, dataclass

STATUS_LABELS = {
    "qualified": "Qualified",
    "unqualified": "Not qualified yet",
    "handoff_requested": "Wants to talk to a person",
}


@dataclass
class LeadSummary:
    status: str            # qualified | unqualified | handoff_requested
    business_type: str
    name: str
    company: str
    contact: str
    need: str
    budget: str
    timeline: str
    score: int | None      # 1-10, None for handoff requests
    summary: str           # one or two sentences for the sales rep

    def to_dict(self) -> dict:
        return asdict(self)

    def to_markdown(self) -> str:
        """Return a readable text representation of the lead summary."""
        title = STATUS_LABELS.get(self.status, self.status)
        if self.score is not None:
            title += f" (score {self.score}/10)"
        lines = [f"### Lead summary: {title}"]
        for label, value in (("Business type", self.business_type), ("Name", self.name),
                             ("Company", self.company), ("Contact", self.contact),
                             ("Need", self.need),
                             ("Budget", self.budget), ("Start", self.timeline)):
            if value:
                lines.append(f"- **{label}:** {value}")
        lines.append(f"\n**For the sales rep:** {self.summary}")
        return "\n".join(lines)


def build_lead_summary(clean: dict, score: int, min_qualified_score: int) -> LeadSummary:
    summary = clean["summary"] or (f"{clean['name']} needs {clean['need']}. "
                                   f"Budget: {clean['budget']}. Start: {clean['timeline']}.")
    return LeadSummary(
        status="qualified" if score >= min_qualified_score else "unqualified",
        business_type=clean["business_type"], name=clean["name"],
        company=clean["company"],
        contact=clean["contact"] or "not provided", need=clean["need"],
        budget=clean["budget"], timeline=clean["timeline"], score=score, summary=summary)


def build_handoff_summary(text: str) -> LeadSummary:
    return LeadSummary(status="handoff_requested", business_type="", name="", company="",
                       contact="", need="", budget="", timeline="", score=None, summary=text)
