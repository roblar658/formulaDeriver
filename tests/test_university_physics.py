"""Enhetstester for ren symbolsk utledning, Unicode-parsing og moderne formelvisning."""

from __future__ import annotations

import unittest

import sympy as sp

from gui.renderer import MathImageRenderer
from symbolic_engine import (
    PRESETS,
    SymbolicFormulaEngine,
    eq_to_unicode_str,
    export_records_html,
    expr_to_latex,
    is_purely_symbolic,
    parse_input_block,
    parse_symbolic_expr,
    verify_expected_formulas,
)


class UniversityPhysicsSymbolicTests(unittest.TestCase):
    def test_parser_exact_rationals_and_unicode_input(self) -> None:
        cache = {}
        expr1 = parse_symbolic_expr("0.5 * m * v^2 + h * c / lambda", cache)
        expr2 = parse_symbolic_expr("½·m·v² + h·c/λ", cache)
        self.assertTrue(is_purely_symbolic(expr1))
        self.assertFalse(expr1.has(sp.Float))
        self.assertEqual(sp.expand(expr1 - expr2), 0)

        eqs, diffs, consts, _ = parse_input_block(
            "d(ω)/d(t) = α  [ω(0)=ω₀]\nE_k = ½·m·v²\nv² = v₀² + 2·a·(x − x₀)",
            "m, a, α, ω₀, v₀, x₀",
        )
        self.assertEqual(len(eqs), 2)
        self.assertEqual(len(diffs), 1)
        self.assertEqual(diffs[0].dep.name, "omega")
        self.assertEqual(diffs[0].rhs.name, "alpha")

    def test_modern_formatting_and_mathtext_renderer(self) -> None:
        cache = {}
        eq = sp.Eq(
            parse_symbolic_expr("I", cache),
            parse_symbolic_expr("-q_0 / (R * C) * exp(-t / (R * C))", cache),
        )
        uni = eq_to_unicode_str(eq)
        tex = expr_to_latex(eq)
        self.assertIn("q₀", uni)
        self.assertIn("e^(", uni)
        self.assertIn(r"\frac", tex)

        renderer = MathImageRenderer()
        if renderer.available:
            png = renderer.render_png_bytes([tex], fontsize=20, fg_color="#0F172A", bg_color="#FFFFFF")
            self.assertIsNotNone(png)
            self.assertTrue(png.startswith(b"\x89PNG"))

    def test_all_university_physics_presets(self) -> None:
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
                    self.assertTrue(bool(rec.unicode_str))
                    self.assertTrue(bool(rec.latex_str))

                html_doc = export_records_html(records[:5], title=preset_name)
                self.assertIn("MathJax", html_doc)

                outcomes = verify_expected_formulas(
                    engine, data["expected"], sym_cache  # type: ignore[arg-type]
                )
                for label, eq_str, ok, _rec in outcomes:
                    self.assertTrue(
                        ok, f"[{preset_name}] Mangler forventet lov '{label}': {eq_str}"
                    )


if __name__ == "__main__":
    unittest.main()
