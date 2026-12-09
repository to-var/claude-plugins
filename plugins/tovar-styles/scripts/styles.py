#!/usr/bin/env python3
"""tovar-styles: runs the style area of the tovar-customize engine. Use the /tovar-styles:change skill."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    from engine.cli import main
    sys.exit(main(areas=("style",)))
