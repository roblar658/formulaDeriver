"""Datamodeller og konstanter for den symbolske formelmotoren."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

import sympy as sp

RESERVED_FUNCTIONS: Dict[str, object] = {
    "pi": sp.pi,
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "exp": sp.exp,
    "log": sp.log,
    "ln": sp.log,
    "sqrt": sp.sqrt,
}

# Prioritering for naturlig venstreside (LHS = RHS) ved visning på tvers av fysikkfag
DISPLAY_PRIORITY = [
    "E_m", "E_rel", "E_ph", "E_rot", "E", "E_k", "E_p", "E_0",
    "U_E", "U_B", "U_int", "U", "W", "W_eng", "Q_H", "Q_C", "Q",
    "P_tot", "P_dyn", "P_h", "P_L", "P_el", "P", "S", "eta",
    "F_opp", "F_B", "F_s", "F", "tau", "emf", "V_el", "V_c", "V_C", "V",
    "E_f", "Phi_B", "I", "q", "C", "L", "R",
    "L_ang", "p_rel", "p_ph", "p", "a_c", "a", "alpha",
    "v_rms", "v", "omega_c", "omega", "theta", "x", "h", "r",
    "N", "A_act", "T_half", "T_c", "T_p", "T", "f", "lambda", "lam", "k_w",
    "gamma", "C_P", "C_V", "Q_vol", "m", "t",
]


@dataclass(frozen=True)
class DiffRule:
    dep: sp.Symbol
    indep: sp.Symbol
    rhs: sp.Expr
    init_indep: Optional[sp.Expr] = None
    init_dep: Optional[sp.Expr] = None
    indefinite: bool = False
    raw_text: str = ""


@dataclass
class FormulaRecord:
    fid: str
    canonical: sp.Expr
    key: str
    display_eq: sp.Eq
    display_str: str
    method: str
    depth: int
    parents: Tuple[str, ...] = field(default_factory=tuple)
    note: str = ""
    unicode_str: str = ""
    latex_str: str = ""
    symbols: frozenset = field(default_factory=frozenset)
    ops: int = 0
    linear_sols: Dict[sp.Symbol, sp.Expr] = field(default_factory=dict, repr=False)
    square_sols: Dict[sp.Symbol, sp.Expr] = field(default_factory=dict, repr=False)
    group_sols: Dict[str, Tuple[sp.Expr, sp.Expr]] = field(default_factory=dict, repr=False)


@dataclass
class EngineConfig:
    max_depth: int = 4
    max_ops: int = 24
    max_vars: int = 6
    max_formulas: int = 200
    beam_width: int = 50
    use_differentiation: bool = True
    use_integration: bool = True
    use_substitution: bool = True
    use_parenthesis_factoring: bool = True
    assume_nonzero_symbols: bool = True
