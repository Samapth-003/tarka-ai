"""Plan, review, critique, and synthesize a decision with cited evidence."""

from decimal import Decimal
from fractions import Fraction
from operator import eq, ge, gt, le, lt
import re


COMPARISONS = {"eq": eq, "gte": ge, "gt": gt, "lte": le, "lt": lt}
DECIMAL = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
DECISIVE_RELATIONS = {
    "supported": {"supports"},
    "contradicted": {"contradicts"},
    "conflicting": {"supports", "contradicts"},
    "insufficient": set(),
}
UNRESOLVED = ("conflicting", "insufficient", "missing")


def _text(record, key):
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be nonempty text.")
    return value.strip()


def _objects(items, label):
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError(f"{label} must be an array of objects.")
    return items


def _decimal(value):
    if len(value) > 50 or not DECIMAL.fullmatch(value):
        raise ValueError(f"Expected a plain decimal string, got {value!r}.")
    return Decimal(value)


def _plan(decision):
    if not isinstance(decision, dict):
        raise ValueError("decision must be an object.")
    question = _text(decision, "question")
    options = _objects(decision.get("options"), "options")
    if not options:
        raise ValueError("Supply at least one option.")
    planned = {}
    for option in options:
        option_id = _text(option, "id")
        if option_id in planned:
            raise ValueError(f"Repeated option ID {option_id!r}.")
        label = _text(option, "label")
        criteria = _objects(option.get("criteria"), f"{option_id} criteria")
        if not criteria:
            raise ValueError(f"{option_id} needs at least one criterion.")
        claim_ids, checked = set(), []
        for criterion in criteria:
            claim_id = _text(criterion, "claim_id")
            if claim_id in claim_ids:
                raise ValueError(f"{option_id} repeats criterion {claim_id!r}.")
            claim_ids.add(claim_id)
            required = criterion.get("required")
            if type(required) is not bool:
                raise ValueError(f"{claim_id}: required must be true or false.")
            weight = criterion.get("weight", 1)
            if type(weight) is not int or not 1 <= weight <= 100:
                raise ValueError(f"{claim_id}: weight must be an integer from 1 to 100.")
            if required and "weight" in criterion:
                raise ValueError(f"{claim_id}: only optional criteria have weights.")
            checked.append({
                "claim_id": claim_id,
                "label": _text(criterion, "label"),
                "required": required,
                "weight": 0 if required else weight,
            })
        planned[option_id] = {"id": option_id, "label": label, "criteria": checked}
    return question, list(planned.values())


def _index_verdicts(report):
    if (
        not isinstance(report, dict)
        or report.get("kind") != "pramaan_verdicts"
        or type(report.get("schema_version")) is not int
        or report["schema_version"] != 1
    ):
        raise ValueError("Supply a PRAMAAN v1 verdict report.")
    indexed = {}
    for verdict in _objects(report.get("verdicts"), "verdicts"):
        claim_id = _text(verdict, "claim_id")
        status = _text(verdict, "status")
        if claim_id in indexed or status not in DECISIVE_RELATIONS:
            raise ValueError(f"Repeated claim ID or unknown status for {claim_id!r}.")
        claim = verdict.get("claim")
        if not isinstance(claim, dict):
            raise ValueError(f"{claim_id}: missing claim definition.")
        for key in ("subject", "period", "metric", "unit"):
            _text(claim, key)
        operator = _text(claim, "operator")
        if operator not in COMPARISONS:
            raise ValueError(f"{claim_id}: unknown operator {operator!r}.")
        target = _decimal(_text(claim, "value"))
        citations = _objects(verdict.get("citations"), f"{claim_id} citations")
        relations = set()
        for citation in citations:
            _text(citation, "quote")
            _text(citation, "url")
            relation = _text(citation, "relation")
            if "observed_value" in citation:
                amount = _decimal(_text(citation, "observed_value"))
                evaluated = "supports" if COMPARISONS[operator](amount, target) else "contradicts"
                if evaluated != relation:
                    raise ValueError(f"{claim_id}: reported relation contradicts the observed value.")
            relations.add(relation)
        if relations != DECISIVE_RELATIONS[status]:
            raise ValueError(f"{claim_id}: citation relations disagree with the reported status.")
        indexed[claim_id] = {"claim": claim, "status": status, "citations": citations}
    return indexed


def _review(planned, verdicts):
    reviewed = []
    for option in planned:
        criteria = []
        for criterion in option["criteria"]:
            verdict = verdicts.get(criterion["claim_id"], {"claim": None, "status": "missing", "citations": []})
            criteria.append({**criterion, **verdict})
        reviewed.append({**option, "criteria": criteria})
    return reviewed


def _critique(reviewed):
    findings, assessed = [], []
    for option in reviewed:
        blocked, pending = False, False
        total, supported, unresolved = 0, 0, 0
        for criterion in option["criteria"]:
            status, weight = criterion["status"], criterion["weight"]
            if status != "supported":
                findings.append({
                    "option_id": option["id"], "claim_id": criterion["claim_id"],
                    "status": status, "required": criterion["required"],
                })
            if criterion["required"]:
                blocked |= status == "contradicted"
                pending |= status in UNRESOLVED
            else:
                total += weight
                if status == "supported":
                    supported += weight
                elif status in UNRESOLVED:
                    unresolved += weight

        if blocked:
            eligibility = "blocked"
        elif pending:
            eligibility = "needs_evidence"
        else:
            eligibility = "eligible"
        assessed.append({
            **option,
            "eligibility": eligibility,
            "optional_score": {"minimum": supported, "maximum": supported + unresolved, "total": total},
        })
    return assessed, findings


def _bound(option, side):
    score = option["optional_score"]
    return Fraction(score[side], score["total"] or 1)


def _optional_rubric(option):
    return tuple(sorted(
        (" ".join(criterion["label"].casefold().split()), criterion["weight"])
        for criterion in option["criteria"] if not criterion["required"]
    ))


def _synthesize(assessed):
    possible = [item for item in assessed if item["eligibility"] != "blocked"]
    eligible = [item for item in possible if item["eligibility"] == "eligible"]
    if not possible:
        return "no_eligible_options", [], "Every option has a contradicted requirement."
    if not eligible:
        return "needs_evidence", [], "No option has support for every requirement."
    if len(possible) == 1:
        return "recommended", [eligible[0]["id"]], "This is the only viable option and it meets every requirement."
    if len({_optional_rubric(option) for option in possible}) != 1:
        return (
            "incomparable_options", [],
            "Viable options have different optional criteria or weights. Use a shared scoring rubric.",
        )

    leader = max(eligible, key=lambda item: _bound(item, "minimum"))
    floor = _bound(leader, "minimum")
    rivals = [item for item in possible if item is not leader and _bound(item, "maximum") >= floor]
    if not rivals:
        return (
            "recommended", [leader["id"]],
            "The option meets every requirement. Its minimum score exceeds every viable rival's maximum.",
        )

    tied = [leader, *rivals]
    if all(
        item["eligibility"] == "eligible"
        and _bound(item, "minimum") == floor == _bound(item, "maximum")
        for item in tied
    ):
        return "tied", [item["id"] for item in tied], "Multiple eligible options have the same final score."

    return "needs_evidence", [], "A rival could tie or win if unresolved criteria are supported."


def _evidence_queue(options):
    unresolved = [
        {
            "option_id": option["id"],
            "option": option["label"],
            "claim_id": criterion["claim_id"],
            "criterion": criterion["label"],
            "required": criterion["required"],
            "weight": criterion["weight"],
            "status": criterion["status"],
        }
        for option in options if option["eligibility"] != "blocked"
        for criterion in option["criteria"] if criterion["status"] in UNRESOLVED
    ]
    return sorted(unresolved, key=lambda item: (not item["required"], -item["weight"]))


def deliberate(decision, verdict_report):
    """Return a TARKA v1 decision report from a question, options, and PRAMAAN verdicts."""
    question, planned = _plan(decision)
    verdicts = _index_verdicts(verdict_report)
    reviewed = _review(planned, verdicts)
    assessed, findings = _critique(reviewed)
    status, selected, rationale = _synthesize(assessed)
    return {
        "kind": "tarka_decision",
        "schema_version": 1,
        "question": question,
        "status": status,
        "selected_option_ids": selected,
        "rationale": rationale,
        "options": assessed,
        "findings": findings,
        "evidence_queue": _evidence_queue(assessed),
        "roles": ["planner", "evidence_reviewer", "critic", "synthesizer"],
    }
