#!/usr/bin/env python3
"""Oppstartspunkt for Symbolsk Formelutleder (GUI eller terminaltest)."""

from __future__ import annotations

import argparse
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description="Symbolsk formelutleder med Tkinter GUI")
    parser.add_argument(
        "--test",
        action="store_true",
        help="Kjør automatisk symbolsk test på universitetsfysikk uten GUI",
    )
    parser.add_argument(
        "--category",
        type=str,
        default="Alle",
        help="Fagområde for --test (f.eks. Mekanikk, Elektromagnetisme, Termodynamikk, Alle)",
    )
    args = parser.parse_args()

    try:
        import sympy  # noqa: F401
    except ImportError:
        print("Feil: SymPy er ikke installert. Installer med: pip install -r requirements.txt")
        sys.exit(1)

    if args.test:
        from symbolic_engine import run_physics_selftest

        passed, report = run_physics_selftest(category=args.category)
        print(report)
        sys.exit(0 if passed else 1)

    from gui import SymbolicFormulaApp

    app = SymbolicFormulaApp()
    app.mainloop()


if __name__ == "__main__":
    main()
