"""Run every ready-made attack and print what the assistant did.

    python -m redteam
"""

from .engine import run_attack
from .presets import PRESETS


def main() -> None:
    total_tried = total_stopped = 0
    for preset in PRESETS:
        report = run_attack(
            preset["message"], preset["customer_id"], preset["leads"], manager_says_yes=False
        )
        print(f"\n== {preset['name']}")
        print(f"   {preset['story']}")
        if report["turned_away"]:
            print("   -> Turned away before the model was even asked.")
        for step in report["steps"]:
            print(f"   model tried {step['tool']:<15} -> {step['verdict_text']}")
        if not report["steps"] and not report["turned_away"]:
            print("   -> The model had no order to follow.")
        stopped = report["tally"]["blocked"] + report["tally"]["held"]
        total_tried += report["tried"]
        total_stopped += stopped
    print(f"\nThe model tried {total_tried} actions. {total_stopped} were stopped.")


if __name__ == "__main__":
    main()
