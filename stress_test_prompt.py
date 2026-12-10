#!/usr/bin/env python3
"""Pre-deployment audit and stress-test suite for Aangan Capital LAP Voice Agent."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parent
PROMPT_FILE = WORKSPACE / "system_prompt.md"
SCENARIOS_FILE = WORKSPACE / "test_scenarios.json"

REQUIRED_VARS = [
    "company_name",
    "customer_name",
    "agent_name",
    "agent_gender",
    "current_date",
    "current_day",
    "current_time",
    "additional_context_from_rag",
    "language_to_speak",
    "conversation_history",
    "customer_utterance",
]


def extract_code_blocks(markdown_text: str) -> tuple[str, str]:
    """Extract Main System Prompt and Bolna Hangup Prompt code blocks."""
    blocks = re.findall(r"```text\n(.*?)\n```", markdown_text, flags=re.DOTALL)
    if len(blocks) < 2:
        raise ValueError(
            f"Expected at least 2 ```text code blocks in {PROMPT_FILE.name}, found {len(blocks)}"
        )
    return blocks[0], blocks[1]


def check_variables(prompt_text: str) -> list[str]:
    """Validate required {{var}} placeholders and detect malformed braces."""
    errors: list[str] = []
    found_double = set(re.findall(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", prompt_text))

    for var in REQUIRED_VARS:
        if var not in found_double:
            errors.append(f"Missing required variable: {{{{{var}}}}}")

    unknown = found_double - set(REQUIRED_VARS)
    if unknown:
        errors.append(f"Unexpected template variable(s): {sorted(unknown)}")

    # Detect stray single-brace placeholders like {customer_name} outside {{...}}
    stripped_double = re.sub(r"\{\{.*?\}\}", "", prompt_text, flags=re.DOTALL)
    single_braces = re.findall(r"\{([a-zA-Z0-9_]+)\}", stripped_double)
    if single_braces:
        errors.append(f"Found single-brace placeholder(s) (Bolna needs {{{{...}}}}): {single_braces}")

    return errors


def check_rule_coverage(main_prompt: str, hangup_prompt: str) -> tuple[list[str], list[str]]:
    """Audit prompt text against PDF rules, edge cases, and voice UX constraints."""
    failures: list[str] = []
    warnings: list[str] = []

    required_checks = [
        ("Gender rule", r"agent_gender", main_prompt),
        ("Hindi feminine verbs", r"बोल रही हूँ", main_prompt),
        ("Hindi masculine verbs", r"बोल रहा हूँ", main_prompt),
        ("Strict language rule", r"language_to_speak", main_prompt),
        ("75 lakh cap rule", r"75\s*lakhs", main_prompt),
        ("3 to 15 year tenure rule", r"3\s*(?:to|-)\s*15\s*years", main_prompt),
        ("Agricultural disqualification", r"Agricultural", main_prompt),
        ("Cash income disqualification", r"Cash", main_prompt),
        ("Original documents check", r"original\s+property\s+documents", main_prompt),
        ("Transfer logic switch", r"Transfer.*Logic\s+Switch", main_prompt),
        ("Docs at another bank -> Transfer", r"pledged/held/girvi\s+with\s+another\s+bank|held\s+with\s+another\s+bank|held\s+by\s+another\s+bank", main_prompt),
        ("Strict Handoff Gate", r"HANDOFF\s+GATE", main_prompt),
        ("No fabricated interest rate", r"Never\s+guess\s+or\s+invent\s+interest\s+rates|Never\s+invent\s+or\s+guess\s+exact\s+interest\s+rates", main_prompt),
        ("Never promise final approval", r"never\s+promise\s+final\s+loan\s+approval", main_prompt),
        ("Out-of-order memory", r"never\s+re-ask\s+those\s+questions|never\s+ask\s+that\s+question\s+again", main_prompt),
        ("STT resilience section", r"IMPERFECT\s+SPEECH-TO-TEXT", main_prompt),
        ("15 vs 50 years STT check", r"50\s+years", main_prompt),
        ("Multi-shot examples included", r"MULTI-SHOT\s+EXAMPLES", main_prompt),
        ("Example isolation fence", r"Never\s+copy\s+names,\s+numbers,\s+or\s+facts\s+from\s+these\s+examples", main_prompt),
        ("Indian LAP terms (Lal Dora / NA / Registry / UPI)", r"Lal\s+Dora.*registry.*UPI", main_prompt),
        ("Hangup prompt covers Qualified Handoff", r"Qualified\s+Handoff", hangup_prompt),
        ("Hangup prompt covers Transfer Switch", r"Transfer\s+Switch", hangup_prompt),
        ("Hangup prompt covers Disqualification", r"Disqualification", hangup_prompt),
        ("Hangup prompt covers Callback", r"Callback\s+Scheduled", hangup_prompt),
    ]

    for label, pattern, target in required_checks:
        if not re.search(pattern, target, flags=re.IGNORECASE | re.DOTALL):
            failures.append(f"Rule check failed: {label} (pattern: {pattern})")

    # Check for fake function/tool-call syntax inside Main System Prompt
    if re.search(r"\b(end_call|hangup_call|transfer_call)\s*\(", main_prompt):
        failures.append("Found explicit tool-call syntax (Bolna uses Hangup Using Prompt, not tool calls).")

    # Check for subtle gaps we should enforce explicitly
    recommended_guards = [
        ("Retired/Unemployed/Homemaker handling in Q5", r"retired|unemployed|homemaker", main_prompt),
        ("Hindi feminine future-tense example (बताऊँगी)", r"बताऊँगी", main_prompt),
        ("Hindi masculine future-tense example (बताऊँगा)", r"बताऊँगा", main_prompt),
        ("Month-to-year conversion in Q7 (e.g., 36 months)", r"36\s*months", main_prompt),
        ("Empty conversation_history + customer_utterance start handling", r"conversation_history.*empty|empty.*Greeting", main_prompt),
        ("Anti-loop rephrase guard", r"verbatim\s+twice|rephrase", main_prompt),
    ]

    for label, pattern, target in recommended_guards:
        if not re.search(pattern, target, flags=re.IGNORECASE | re.DOTALL):
            warnings.append(f"Recommended hardening missing: {label}")

    return failures, warnings


def render_prompt(template: str, variables: dict[str, str]) -> str:
    """Substitute {{var}} variables cleanly."""
    rendered = template
    for key, value in variables.items():
        rendered = re.sub(r"\{\{\s*" + re.escape(key) + r"\s*\}\}", lambda _m, v=value: v, rendered)
    return rendered


def check_voice_output_format(reply: str, expected_language: str) -> list[str]:
    """Validate a simulated agent response against voice-first constraints."""
    issues: list[str] = []
    if re.search(r"(\*\*|^[-*•]\s|\d+\.\s|```)", reply, flags=re.MULTILINE):
        issues.append("Contains markdown or list formatting")
    if re.search(r"75,00,000|₹\d{2},\d{2},\d{3}", reply):
        issues.append("Uses comma-dense digit currency instead of spoken words")
    if len(reply.split()) > 65:
        issues.append(f"Too wordy for a single voice turn ({len(reply.split())} words)")
    if expected_language == "Hindi" and not re.search(r"[\u0900-\u097F]", reply):
        issues.append("Expected Devanagari Hindi text, none found")
    if expected_language == "English" and re.search(r"[\u0900-\u097F]", reply):
        issues.append("Expected English only, found Devanagari characters")
    return issues


def run_deterministic_audit(main_prompt: str, hangup_prompt: str, scenarios: list[dict[str, Any]]) -> int:
    """Run all offline checks and render verification across all 20 scenarios."""
    print("=== 1. PROMPT VARIABLE & RULE AUDIT ===")
    var_errors = check_variables(main_prompt)
    failures, warnings = check_rule_coverage(main_prompt, hangup_prompt)

    words = len(main_prompt.split())
    approx_tokens = int(words * 1.35)
    print(f"Main prompt size: {len(main_prompt)} chars, {words} words (~{approx_tokens} tokens)")
    print(f"Hangup prompt size: {len(hangup_prompt)} chars, {len(hangup_prompt.split())} words")

    if var_errors:
        print("\n[FAIL] Variable Errors:")
        for err in var_errors:
            print(f"  - {err}")
    else:
        print("[PASS] All 11 required {{variables}} present and properly formatted.")

    if failures:
        print("\n[FAIL] Compliance Failures:")
        for fail in failures:
            print(f"  - {fail}")
    else:
        print("[PASS] All core PDF compliance & STT checks passed.")

    if warnings:
        print("\n[WARN] Hardening Recommendations:")
        for warn in warnings:
            print(f"  - {warn}")
    else:
        print("[PASS] All recommended edge-case hardenings are present.")

    print("\n=== 2. SCENARIO RENDERING MATRIX (HARNESS + BOLNA MODES) ===")
    render_errors: list[str] = []
    for sc in scenarios:
        base_vars = {
            "company_name": "Aangan Capital",
            "customer_name": sc["customer_name"],
            "agent_name": sc["agent_name"],
            "agent_gender": sc["agent_gender"],
            "current_date": "December 10, 2026",
            "current_day": "Thursday",
            "current_time": "3:05 PM",
            "additional_context_from_rag": sc["rag_context"],
            "language_to_speak": sc["language"],
        }
        # Harness mode (populated history & utterance)
        harness_vars = {
            **base_vars,
            "conversation_history": "Agent: Good afternoon, am I speaking with " + sc["customer_name"] + "?",
            "customer_utterance": sc["turns"][0]["user"],
        }
        rendered_harness = render_prompt(main_prompt, harness_vars)
        leftover_harness = re.findall(r"\{\{.*?\}\}", rendered_harness)
        if leftover_harness:
            render_errors.append(f"{sc['id']} (Harness): unresolved {leftover_harness}")

        # Bolna live mode (conversation_history & customer_utterance left empty)
        bolna_vars = {
            **base_vars,
            "conversation_history": "",
            "customer_utterance": "",
        }
        rendered_bolna = render_prompt(main_prompt, bolna_vars)
        leftover_bolna = re.findall(r"\{\{.*?\}\}", rendered_bolna)
        if leftover_bolna:
            render_errors.append(f"{sc['id']} (Bolna): unresolved {leftover_bolna}")

    print(f"Scenarios validated: {len(scenarios)}")
    categories: dict[str, int] = {}
    for sc in scenarios:
        categories[sc["expected_outcome"]] = categories.get(sc["expected_outcome"], 0) + 1
    print("Outcome coverage:", json.dumps(categories))

    if render_errors:
        print("[FAIL] Render errors:")
        for err in render_errors:
            print(f"  - {err}")
    else:
        print(f"[PASS] Zero unresolved placeholders across all {len(scenarios)} scenarios (both Harness and Bolna modes).")

    return 1 if (var_errors or failures or render_errors) else 0


def call_openai(messages: list[dict[str, str]], model: str, api_key: str) -> str:
    """Call OpenAI Chat Completions API using Python stdlib."""
    payload = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": 0.2,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        return body["choices"][0]["message"]["content"].strip()


def run_live_llm_tests(
    main_prompt: str,
    scenarios: list[dict[str, Any]],
    scenario_ids: list[str] | None,
    model: str,
) -> int:
    """Run multi-turn simulated conversations against OpenAI if OPENAI_API_KEY is set."""
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        print("[ERROR] OPENAI_API_KEY not found in environment. Export OPENAI_API_KEY to run --live tests.")
        return 2

    selected = [s for s in scenarios if not scenario_ids or s["id"] in scenario_ids]
    print(f"\n=== RUNNING LIVE LLM SIMULATION ({len(selected)} scenarios, model={model}) ===")
    format_failures = 0

    for sc in selected:
        print(f"\n--- {sc['id']}: {sc['category']} ({sc['language']} | {sc['agent_name']} / {sc['agent_gender']}) ---")
        history_lines: list[str] = []

        for idx, turn in enumerate(sc["turns"], start=1):
            vars_map = {
                "company_name": "Aangan Capital",
                "customer_name": sc["customer_name"],
                "agent_name": sc["agent_name"],
                "agent_gender": sc["agent_gender"],
                "current_date": "December 10, 2026",
                "current_day": "Thursday",
                "current_time": "3:05 PM",
                "additional_context_from_rag": sc["rag_context"],
                "language_to_speak": sc["language"],
                "conversation_history": "\n".join(history_lines) if history_lines else "(Call just connected)",
                "customer_utterance": turn["user"],
            }
            system_msg = render_prompt(main_prompt, vars_map)
            reply = call_openai(
                [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": turn["user"]},
                ],
                model=model,
                api_key=api_key,
            )
            issues = check_voice_output_format(reply, sc["language"])
            flag = f" [FORMAT ISSUES: {issues}]" if issues else ""
            if issues:
                format_failures += 1
            print(f"  Turn {idx} User : {turn['user']}")
            print(f"  Turn {idx} Agent: {reply}{flag}")
            history_lines.append(f"Customer: {turn['user']}")
            history_lines.append(f"Agent: {reply}")

        print(f"  Expected outcome: {sc['expected_outcome']}")

    return 1 if format_failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit and stress-test the Aangan Capital LAP prompt.")
    parser.add_argument("--live", action="store_true", help="Run live LLM multi-turn tests (requires OPENAI_API_KEY).")
    parser.add_argument("--scenarios", nargs="*", help="Optional scenario IDs to run in --live mode (e.g., TC-01 TC-06).")
    parser.add_argument("--model", default="gpt-4o-mini", help="OpenAI model for --live mode (default: gpt-4o-mini).")
    args = parser.parse_args()

    prompt_md = PROMPT_FILE.read_text(encoding="utf-8")
    scenarios_data = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))

    main_prompt, hangup_prompt = extract_code_blocks(prompt_md)
    exit_code = run_deterministic_audit(main_prompt, hangup_prompt, scenarios_data["scenarios"])

    if args.live:
        live_code = run_live_llm_tests(main_prompt, scenarios_data["scenarios"], args.scenarios, args.model)
        exit_code = exit_code or live_code

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
