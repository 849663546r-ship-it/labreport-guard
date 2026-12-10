"""LabReport Guard — an OpenMinion agent that checks lab reports for gaps.

Workflow (one useful, repeatable job): given the plain text of a student
lab report, deterministically scan for required sections, figure captions
and a conclusion, then let an OpenMinion agent turn those facts into a
short fix-list. Code collects facts; the model only reasons over them.

Modes:
  --offline   deterministic scan only, no model / no API key needed
  (default)   OpenMinion Agent with run-scoped tools (needs a provider
              configured via `openminion setup`, e.g. Cortensor Portal
              or any OpenAI-compatible provider)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REQUIRED_SECTIONS = {
    "title": [r"实验报告", r"lab report"],
    "identity": [r"姓名", r"学号", r"student"],
    "objective": [r"实验目的", r"objective", r"实验内容"],
    "results": [r"实验结果", r"results", r"波形", r"figure", r"图\s*\d"],
    "conclusion": [r"结论", r"conclusion", r"分析", r"稳定", r"误差"],
}

FIGURE_RE = re.compile(r"(图\s*\d+|figure\s*\d+|fig\.\s*\d+)", re.IGNORECASE)
PLACEHOLDER_RE = re.compile(r"(此处粘贴|TODO|XXX|待补充|placeholder)", re.IGNORECASE)


def scan_report(text: str) -> dict:
    """Deterministic fact collection. No model involved."""
    sections = {}
    for name, patterns in REQUIRED_SECTIONS.items():
        sections[name] = any(re.search(p, text, re.IGNORECASE) for p in patterns)
    figures = FIGURE_RE.findall(text)
    placeholders = PLACEHOLDER_RE.findall(text)
    missing = [name for name, present in sections.items() if not present]
    score = round(100 * (len(sections) - len(missing)) / len(sections))
    if placeholders:
        score = max(0, score - 10 * len(placeholders))
    return {
        "sections_present": sections,
        "missing_sections": missing,
        "figure_captions": len(figures),
        "placeholders_left": len(placeholders),
        "score": score,
        "verdict": "ready" if score >= 80 and not placeholders else "needs fixes",
    }


def offline_report(text: str) -> str:
    facts = scan_report(text)
    lines = [f"Verdict: {facts['verdict']}  (score {facts['score']}/100)"]
    if facts["missing_sections"]:
        lines.append("Missing sections: " + ", ".join(facts["missing_sections"]))
    lines.append(f"Figure captions found: {facts['figure_captions']}")
    if facts["placeholders_left"]:
        lines.append(
            f"WARNING: {facts['placeholders_left']} placeholder(s) left "
            "(e.g. '此处粘贴') — paste the missing results before submitting."
        )
    if facts["verdict"] == "ready":
        lines.append("No blocking gaps found. Safe to submit.")
    return "\n".join(lines)


def agent_report(text: str) -> str:
    """Model-backed run through the OpenMinion 0.1 Python SDK."""
    from openminion import Agent, tool

    @tool(min_scope="READ_ONLY", idempotent=True)
    def scan_lab_report(report_text: str) -> str:
        """Scan lab report text for required sections, figures, placeholders."""
        return json.dumps(scan_report(report_text), ensure_ascii=False)

    with Agent(
        instructions=(
            "You are LabReport Guard. Always call scan_lab_report first. "
            "Then give a short fix-list based only on the tool facts. "
            "Never invent sections or figures that are not in the facts."
        ),
        tools=[scan_lab_report],
        forced_tools=["scan_lab_report"],
        session_id="labreport-guard",
    ) as agent:
        result = agent.run(
            "Check this lab report and list what to fix before submitting:\n\n"
            + text[:11000]  # stay under OpenMinion's 12k task-context cap
        )
    return result.text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LabReport Guard")
    parser.add_argument("file", help="plain-text lab report (.txt/.md)")
    parser.add_argument("--offline", action="store_true",
                        help="deterministic scan only, no model needed")
    parser.add_argument("--json", action="store_true", help="print facts as JSON")
    args = parser.parse_args(argv)

    text = Path(args.file).read_text(encoding="utf-8", errors="replace")
    if args.json:
        print(json.dumps(scan_report(text), ensure_ascii=False, indent=2))
    elif args.offline:
        print(offline_report(text))
    else:
        try:
            print(agent_report(text))
        except Exception as exc:  # provider not configured, timeout, etc.
            print(f"Model run failed ({type(exc).__name__}: {exc})", file=sys.stderr)
            print("Falling back to offline scan:\n", file=sys.stderr)
            print(offline_report(text))
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
