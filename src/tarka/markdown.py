"""Render a TARKA decision report as readable Markdown."""

from html import escape
import re


MARKDOWN_SPECIAL = re.compile(r"[\\`*_{}\[\]|~]")


def _inline(text):
    return MARKDOWN_SPECIAL.sub(lambda match: "\\" + match[0], escape(" ".join(text.split())))


def _label(status):
    return status.replace("_", " ").capitalize()


def render_markdown(report):
    lines = [
        "# Decision report", "", _inline(report["question"]), "",
        f"**Outcome** {_label(report['status'])}", "", report["rationale"], "",
        "| Option | Eligibility | Optional score range |",
        "| --- | --- | --- |",
    ]
    for option in report["options"]:
        score = option["optional_score"]
        score_range = (
            f"{score['minimum']} to {score['maximum']} of {score['total']}"
            if score["total"] else "No optional criteria"
        )
        label = _inline(option["label"])
        if option["id"] in report["selected_option_ids"]:
            label = f"**{label}**"
        lines.append(f"| {label} | {_label(option['eligibility'])} | {score_range} |")

    if report["evidence_queue"]:
        lines.extend(["", "## Evidence to review", ""])
        for item in report["evidence_queue"]:
            priority = "Required" if item["required"] else f"Optional, weight {item['weight']}"
            lines.append(
                f"- **{_inline(item['option'])}** · {_inline(item['criterion'])}"
                f" ({priority}, {_label(item['status']).lower()})"
            )

    lines.extend(["", "## Criteria and sources"])
    for option in report["options"]:
        lines.extend(["", f"### {_inline(option['label'])}", ""])
        for criterion in option["criteria"]:
            importance = "required" if criterion["required"] else "optional"
            lines.append(
                f"- {_inline(criterion['label'])} ({importance}) · {_label(criterion['status'])}"
            )
            for citation in criterion["citations"]:
                lines.append(
                    f"  - {_label(citation['relation'])} · “{_inline(citation['quote'])}”"
                    f" · {_inline(citation['url'])}"
                )

    return "\n".join(lines) + "\n"
