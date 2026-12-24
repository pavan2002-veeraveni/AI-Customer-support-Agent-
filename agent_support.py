"""Root Topic 8 assessment wrapper for agent_support.py."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.agents.agent_support import handle  # noqa: E402, F401

if __name__ == "__main__":
    tid = sys.argv[1] if len(sys.argv) > 1 else "TKT-101"
    msg = sys.argv[2] if len(sys.argv) > 2 else "My account was charged twice this month. Can you help?"
    print(json.dumps(handle(tid, msg), indent=2))
