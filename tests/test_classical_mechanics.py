"""Enhetstester for ren symbolsk utledning i klassisk mekanikk."""

from __future__ import annotations

import unittest

import sympy as sp

from symbolic_engine import (
    PRESETS,
    SymbolicFormulaEngine,
    is_purely_symbolic,
    parse_input_block,
    parse_symbolic_expr,
    verify_expected_formulas,
)


class ClassicalMechanicsSymbolicTests(unittest.TestCase):
    def test_parser_produces_exact_rationals_no_floats(self) -> None:
        cache = {}
        expr = parse_symbolic_expr("0.5 * m * v^2 + 1/3 * k * x^2", cache)
        self.assertTrue(is_purely_symbolic(expr))
        self.assertFalse(expr.has(sp.Float))

    def test_all_classical_mechanics_presets(self) -> None:
        for preset_name, data in PRESETS.items():
            with self.subTest(preset=preset_name):
                eqs, diffs, consts, sym_cache = parse_input_block(
                    str(data["formulas"]), str(data["constants"])
                )
                engine = SymbolicFormulaEngine(data["config"])  # type: ignore[arg-type]
                records = engine.run(eqs, diffs, consts)

                self.assertGreater(len(records), 0)
                for rec in records:
                    self.assertTrue(
                        is_purely_symbolic(rec.canonical),
                        f"Fant ikke-symbolsk uttrykk i {rec.fid}: {rec.canonical}",
                    )

                outcomes = verify_expected_formulas(
                    engine, data["expected"], sym_cache  # type: ignore[arg-type]
                )
                for label, eq_str, ok, _rec in outcomes:
                    self.assertTrue(
                        ok, f"[{preset_name}] Mangler forventet lov '{label}': {eq_str}"
                    )


if __name__ == "__main__":
    unittest.main()
