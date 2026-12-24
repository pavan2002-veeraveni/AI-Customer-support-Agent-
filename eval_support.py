"""Root Topic 8 assessment runner: executes baseline (v1) and improved (v2) over all 50 labelled cases."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.database.connection import SessionLocal, init_db  # noqa: E402
from app.services.evaluation import run_evaluation  # noqa: E402


def main() -> None:
    init_db()
    with SessionLocal() as db:
        print("Running baseline evaluation (v1: single-chunk, no synonym boost, no ticket memory)...")
        v1 = run_evaluation(db=db, label="v1", use_improvement=False, write_artifacts=True)
        print("v1 metrics:", json.dumps(v1["metrics"], indent=2))

        print("\nRunning improved evaluation (v2: semantic chunking, title/keyword boost, synonym expansion, 3-ticket memory)...")
        v2 = run_evaluation(db=db, label="v2", use_improvement=True, write_artifacts=True)
        print("v2 metrics:", json.dumps(v2["metrics"], indent=2))

    # Write root-level evaluation_results.json copy for Topic 8 checklist
    (ROOT / "evaluation_results.json").write_text(json.dumps(v2, indent=2, ensure_ascii=False), encoding="utf-8")

    # Compute exact before/after delta
    m1, m2 = v1["metrics"], v2["metrics"]
    print("\n=== BEFORE vs AFTER DELTA (v2 - v1) ===")
    for key in ("correctness", "containment", "escalation_precision", "escalation_recall", "escalation_accuracy", "harmful_actions", "avg_cost_usd"):
        delta = round(m2[key] - m1[key], 5)
        sign = "+" if delta > 0 else ""
        print(f"  {key:22s}: v1={m1[key]} -> v2={m2[key]} ({sign}{delta})")


if __name__ == "__main__":
    main()
