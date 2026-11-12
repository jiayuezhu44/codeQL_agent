"""Explicit plan snapshots and chronological, lossless retry history."""
import json
import re


def assistant_messages(output):
    messages = []
    structured = False
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(event, dict):
            continue
        structured = True
        item = event.get("item", {})
        msg = event.get("msg", {})
        if event.get("type") == "item.completed" and item.get("type") == "agent_message":
            messages.append(item.get("text", ""))
        elif msg.get("type") == "agent_message":
            messages.append(msg.get("message", ""))
    return messages if structured else [output]


def extract_initial_plan(output):
    """Keep the final planning response, not the preceding progress messages."""
    messages = assistant_messages(output)
    if not messages:
        return ""
    text = next((m for m in reversed(messages) if "[PHASE_2_COMPLETE]" in m), messages[-1]).strip()
    text = text.replace("[PHASE_2_COMPLETE]", "").strip()
    heading = re.search(r"(?m)^#{2,3} (?:Rule Understanding|Implementation Plan|Vulnerability Research Summary)", text)
    return text[heading.start():] if heading else text


def extract_iteration_plan(output):
    for message in reversed(assistant_messages(output)):
        matches = re.findall(r"\[ITERATION_PLAN\]\s*(.*?)\s*\[/ITERATION_PLAN\]", message, re.S)
        for plan in reversed(matches):
            if plan.strip():
                return plan.strip()
    return ""


def build_history(initial_plan, feedback_history):
    return "## Initial Plan\n" + (initial_plan or "Not provided") + "\n\n" + "\n\n".join(feedback_history)
