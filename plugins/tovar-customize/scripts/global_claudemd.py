#!/usr/bin/env python3
"""global-claudemd: runs the memory area of the tovar-customize engine. Use the /tovar-customize:global-claudemd skill."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    from engine.cli import main
    sys.exit(main(areas=("memory",)))
