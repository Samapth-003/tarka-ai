import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tarka import deliberate


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def claim(identifier, status):
    relations = {
        "supported": ["supports"], "contradicted": ["contradicts"],
        "conflicting": ["supports", "contradicts"], "insufficient": [],
    }
    return {
        "claim_id": identifier, "status": status,
        "claim": {
            "subject": "Demo", "metric": "cost", "value": "100",
            "operator": "lte", "unit": "INR", "period": "2026-Q4",
        },
        "citations": [
            {"relation": relation, "quote": "Sample evidence", "url": f"https://demo.example/{relation}"}
            for relation in relations[status]
        ],
    }


def option(identifier, *criteria):
    return {
        "id": identifier, "label": identifier,
        "criteria": [
            {"claim_id": item, "label": item, "required": required}
            for item, required in criteria
        ],
    }


def decision(*options):
    return {"question": "Which option should we choose?", "options": list(options)}


def verdicts(*items):
    return {"schema_version": 1, "kind": "pramaan_verdicts", "verdicts": list(items)}


class DeliberateTests(unittest.TestCase):
    def test_standalone_fixture_recommends_aster_and_retains_sources(self):
        inputs = [json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
                  for name in ("decision.json", "verdicts.json")]
        report = deliberate(*inputs)
        self.assertEqual(report["status"], "recommended")
        self.assertEqual(report["selected_option_ids"], ["aster"])
        aster, birch = report["options"]
        self.assertEqual(aster["optional_score"], {"minimum": 0, "maximum": 3, "total": 3})
        self.assertEqual(birch["eligibility"], "blocked")
        self.assertTrue(aster["criteria"][0]["citations"][0]["quote"])

    def test_unresolved_rival_can_prevent_recommendation(self):
        report = deliberate(
            decision(option("A", ("a", True)), option("B", ("b", True))),
            verdicts(claim("a", "supported"), claim("b", "conflicting")),
        )
        self.assertEqual(report["status"], "needs_evidence")
        self.assertEqual(report["selected_option_ids"], [])
        self.assertEqual(report["options"][1]["eligibility"], "needs_evidence")

    def test_dominant_option_can_win_with_incomplete_own_evidence(self):
        first = option("A", ("a", True), ("a2", False), ("a3", False))
        second = option("B", ("b", True), ("b2", False), ("b3", False))
        for candidate in (first, second):
            candidate["criteria"][1].update(label="Priority", weight=3)
            candidate["criteria"][2]["label"] = "Extras"
        report = deliberate(
            decision(first, second),
            verdicts(claim("a", "supported"), claim("a2", "supported"), claim("b", "supported"),
                     claim("b2", "contradicted"), claim("b3", "supported")),
        )
        self.assertEqual(report["selected_option_ids"], ["A"])
        self.assertEqual(report["options"][0]["optional_score"], {"minimum": 3, "maximum": 4, "total": 4})

    def test_tie_and_all_blocked_are_distinct(self):
        inputs = decision(option("A", ("a", True)), option("B", ("b", True)))
        result = deliberate(inputs, verdicts(claim("a", "supported"), claim("b", "supported")))
        self.assertEqual(result["status"], "tied")
        self.assertEqual(result["selected_option_ids"], ["A", "B"])
        result = deliberate(inputs, verdicts(claim("a", "contradicted"), claim("b", "contradicted")))
        self.assertEqual(result["status"], "no_eligible_options")
        self.assertEqual(result["selected_option_ids"], [])

    def test_missing_verdict_unknown_does_not_pass(self):
        report = deliberate(decision(option("A", ("a", True))), verdicts())
        self.assertEqual(report["status"], "needs_evidence")
        self.assertEqual(report["options"][0]["criteria"][0]["status"], "missing")

    def test_evidence_claims_require_consistent_relations(self):
        entry = claim("a", "supported")
        entry["citations"] = []
        with self.assertRaisesRegex(ValueError, "citation relations disagree"):
            deliberate(decision(option("A", ("a", True))), verdicts(entry))

    def test_observed_values_are_checked_against_claim_threshold(self):
        entry = claim("a", "supported")
        entry["citations"][0]["observed_value"] = "100.000000000000000001"
        with self.assertRaisesRegex(ValueError, "reported relation contradicts the observed value"):
            deliberate(decision(option("A", ("a", True))), verdicts(entry))

    def test_unlike_criteria_or_weights_are_incomparable(self):
        first = option("A", ("a", False))
        second = option("B", ("b", False))
        reports = verdicts(claim("a", "supported"), claim("b", "contradicted"))
        report = deliberate(decision(first, second), reports)
        self.assertEqual(report["status"], "incomparable_options")
        self.assertEqual(report["selected_option_ids"], [])
        second["criteria"][0].update(label=" A ", weight=2)
        self.assertEqual(deliberate(decision(first, second), reports)["status"], "incomparable_options")
        second["criteria"][0]["weight"] = 1
        self.assertEqual(deliberate(decision(first, second), reports)["selected_option_ids"], ["A"])

    def test_evidence_queue_prioritizes_required_and_skips_blocked_options(self):
        viable = option("A", ("a", False), ("b", True), ("c", False))
        viable["criteria"][2]["weight"] = 3
        blocked = option("B", ("d", True), ("e", True))
        report = deliberate(decision(viable, blocked), verdicts(claim("d", "contradicted")))
        self.assertEqual([item["claim_id"] for item in report["evidence_queue"]], ["b", "c", "a"])

    def test_cli_markdown_and_input_protection(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "decision.json"
            original = (EXAMPLES / "decision.json").read_text(encoding="utf-8")
            target.write_text(original, encoding="utf-8")
            command = [
                sys.executable, "-m", "tarka", str(target), str(EXAMPLES / "verdicts.json"),
                "--format", "markdown",
            ]
            result = subprocess.run(command, capture_output=True, encoding="utf-8", check=True)
            for text in (
                "**Aster**", "| Birch | Blocked", "## Evidence to review", "https://aster.example/service-spec",
            ):
                self.assertIn(text, result.stdout)
            result = subprocess.run([*command, "-o", str(target)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("must differ from every input file", result.stderr)
            self.assertEqual(target.read_text(encoding="utf-8"), original)
