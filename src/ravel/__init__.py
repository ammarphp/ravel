"""Scientific investigation with explicit evidence and decisions."""
import os

if os.getenv("RAVEL_CHANGED"):  # this study runs on a changed copy of the program, see repair.py
    __path__.insert(0, os.environ["RAVEL_CHANGED"])
