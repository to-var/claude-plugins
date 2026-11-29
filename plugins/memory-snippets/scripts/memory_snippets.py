#!/usr/bin/env python3
"""memory-snippets: runs the memory area of the customize engine. Use the /memory-snippets:manage skill."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    from engine.cli import main
    sys.exit(main(areas=("memory",)))
