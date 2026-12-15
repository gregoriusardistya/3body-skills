"""Tests import skill scripts: write no __pycache__ into a skill folder, also from child processes."""
import os
import sys

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
