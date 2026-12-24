"""Rent symbolsk motor for automatisk formelutledning i universitetsfysikk."""

from .algebra import (
    canonicalize_zero_expr,
    choose_display_equation,
    eq_to_readable_str,
    extract_group_solutions,
    is_purely_symbolic,
    solve_linear,
    solve_pure_power,
)
from .engine import SymbolicFormulaEngine
from .formatting import (
    eq_to_unicode_str,
    export_records_html,
    expr_to_latex,
    symbol_to_latex,
    symbol_to_unicode,
)
from .models import DiffRule, EngineConfig, FormulaRecord
from .parser import normalize_unicode_math, parse_input_block, parse_symbolic_expr
from .presets import (
    CATEGORIES,
    PRESETS,
    run_classical_mechanics_selftest,
    run_physics_selftest,
    verify_expected_formulas,
)

__all__ = [
    "CATEGORIES",
    "DiffRule",
    "EngineConfig",
    "FormulaRecord",
    "PRESETS",
    "SymbolicFormulaEngine",
    "canonicalize_zero_expr",
    "choose_display_equation",
    "eq_to_readable_str",
    "eq_to_unicode_str",
    "export_records_html",
    "expr_to_latex",
    "extract_group_solutions",
    "is_purely_symbolic",
    "normalize_unicode_math",
    "parse_input_block",
    "parse_symbolic_expr",
    "run_classical_mechanics_selftest",
    "run_physics_selftest",
    "solve_linear",
    "solve_pure_power",
    "symbol_to_latex",
    "symbol_to_unicode",
    "verify_expected_formulas",
]
