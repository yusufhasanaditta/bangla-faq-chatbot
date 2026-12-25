"""Score the bot on questions worded differently from faq.json: python evaluate.py"""

import json
import sys
from pathlib import Path

from faqbot.engine import FaqBot

DATA = Path(__file__).parent / "data"


def evaluate(bot: FaqBot, path: Path) -> dict[str, tuple[int, int]]:
    """Print every miss and return (correct, total) for each group."""
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    groups = {"in_scope": [], "out_of_scope": []}
    for question, expected in cases:
        reply = bot.ask(question)
        groups["in_scope" if expected else "out_of_scope"].append(reply.faq_id == expected)
        if reply.faq_id != expected:
            print(f"  MISS {question} | want {expected} | got {reply.faq_id} ({reply.confidence:.2f})")
    return {name: (sum(hits), len(hits)) for name, hits in groups.items()}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    bot = FaqBot.from_file(DATA / "faq.json")
    for name in ("eval_dev.json", "eval_heldout.json"):
        print(name)
        for group, (correct, total) in evaluate(bot, DATA / name).items():
            print(f"  {group}: {correct}/{total}")


if __name__ == "__main__":
    main()
