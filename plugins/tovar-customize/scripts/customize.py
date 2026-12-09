#!/usr/bin/env python3
"""customize: runs sets, parts, status and undo of the customize engine. Use the /tovar-customize:* skills."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

AREAS = ("set", "spinner", "tips", "startup", "agent-names", "all", "status", "restore")

if __name__ == "__main__":
    from engine.cli import main
    sys.exit(main(areas=AREAS))
