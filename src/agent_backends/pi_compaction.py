"""Experiment settings and trusted evaluator feedback (never classify MCP text)."""
import re
import math

MODES = ("off", "native", "priority", "layered")


def compaction_mode(env):
    mode = env.get("PI_COMPACTION_MODE", "off")
    if mode not in MODES:
        raise ValueError(f"PI_COMPACTION_MODE must be one of {MODES}")
    return mode


def feedback_blocks(feedback):
    headings = {
        "Successfully targeted positive samples:": "TP",
        "Missed positive samples (focus on these):": "FN",
        "False positives (hit negative samples):": "FP",
    }
    # Called only for Python-generated evaluation feedback. Exact heading and
    # indented sample lines avoid classifying unrelated prose or tool results.
    result = []
    for heading, outcome in headings.items():
        pattern = re.escape("**" + heading + "**") + r"\n(?:   [^\n]*(?:\n|$))+"
        for match in re.finditer(pattern, feedback):
            result.append({"text": match.group(), "outcome": outcome})
    return result


def feedback_outcome(feedback):
    """Classify a complete evaluator round; never split it into sample sections."""
    if re.search(r"Compilation failed|Error in iteration|Execution failed", feedback, re.I):
        return "UNKNOWN"
    analysis = feedback.rsplit("## Detailed Evaluation Analysis", 1)[-1]
    positive = re.search(r"\*\*Positive Sample Coverage\*\*:\s*(\d+)/(\d+)", analysis)
    negative = re.search(r"\*\*Negative Sample Correctness\*\*:\s*(\d+)/(\d+)", analysis)
    if positive and negative:
        tp, total_positive = map(int, positive.groups())
        tn, total_negative = map(int, negative.groups())
        if total_positive > tp:
            return "FN"
        if total_negative > tn:
            return "FP"
        return "TP" if tp else "TN"
    outcomes = {b["outcome"] for b in feedback_blocks(feedback)}
    for outcome in ("FN", "FP", "TP"):
        if outcome in outcomes:
            return outcome
    return "UNKNOWN"


def select_feedback_history(history, build_prompt, *, trigger_tokens=244800,
                            target_chars=587520, target_tokens=195840):
    """Remove whole older rounds only when the constructed user prompt is too big.

    The latest three feedback rounds stay pinned. Same-category ties discard oldest first.
    Token estimates match Pi's text-length/4 heuristic, not a provider tokenizer.
    """
    def estimate(text):
        return math.ceil(len(text.encode("utf-16-le")) / 8)
    kept = list(range(len(history)))
    original = build_prompt(history)
    prompt = original
    triggered = estimate(prompt) >= trigger_tokens
    removed = []
    rank = {"TP": 0, "TN": 0, "FP": 1, "FN": 2, "UNKNOWN": 3}
    outcomes = [feedback_outcome(text) for text in history]
    fits = lambda: len(prompt) < target_chars and estimate(prompt) < target_tokens
    if triggered:
        for index in sorted(range(max(0, len(history) - 3)), key=lambda i: (rank[outcomes[i]], i)):
            if fits():
                break
            kept.remove(index)
            removed.append(index + 1)
            prompt = build_prompt([history[i] for i in kept])
    return prompt, dict(triggered=triggered, satisfied=not triggered or fits(),
        chars_before=len(original), chars_after=len(prompt),
        estimated_tokens_before=estimate(original), estimated_tokens_after=estimate(prompt),
        retained_rounds=[i + 1 for i in kept], removed_rounds=removed,
        outcomes=outcomes, unit="complete_feedback_round", target_chars=target_chars,
        target_tokens=target_tokens, trigger_tokens=trigger_tokens)
