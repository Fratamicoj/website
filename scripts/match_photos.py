#!/usr/bin/env python3
"""Run the photos stage and its prerequisites using the shared family library."""
from pathlib import Path
import sys

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from scripts.family_library import main
    sys.exit(main("photos"))
