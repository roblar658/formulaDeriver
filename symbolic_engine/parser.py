"""Strengt symbolsk parser for ligninger, differensialrelasjoner og konstanter (ASCII + Unicode)."""

from __future__ import annotations

import keyword
import re
from typing import Dict, List, Optional, Set, Tuple

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    rationalize,
    standard_transformations,
)

from .algebra import is_purely_symbolic
from .models import DiffRule, RESERVED_FUNCTIONS

DIFF_LINE_RE = re.compile(
    r"^\s*d\(\s*([^()]+?)\s*\)\s*/\s*d\(\s*([^()]+?)\s*\)\s*=\s*(.+?)"
    r"(?:\s*\[\s*([^\]]+)\s*\])?\s*$"
)
INIT_COND_RE = re.compile(
    r"^\s*([^()]+?)\s*\(\s*([^)]+)\s*\)\s*=\s*(.+)\s*$"
)

SAFE_KEYWORD_ALIASES: Dict[str, str] = {
    "lambda": "__sym_lambda__",
}

UNICODE_TO_GREEK: Dict[str, str] = {
    "α": "alpha",
    "β": "beta",
    "γ": "gamma",
    "δ": "delta",
    "Δ": "Delta",
    "ε": "eps",
    "η": "eta",
    "θ": "theta",
    "λ": "lambda",
    "μ": "mu",
    "ν": "nu",
    "π": "pi",
    "ρ": "rho",
    "σ": "sigma",
    "τ": "tau",
    "φ": "phi",
    "Φ": "Phi",
    "ω": "omega",
    "Ω": "Omega",
    "ℰ": "emf",
}

SUBSCRIPT_TO_ASCII = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
SUPERSCRIPT_TO_ASCII = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def normalize_unicode_math(text: str) -> str:
    """
    Konverterer brukervennlig Unicode-matematikk (f.eks. v² = v₀² + 2·a·(x − x₀), ω, λ, π, √)
    til eksakt ASCII-syntaks slik at brukeren kan lime inn eller taste pene symboler direkte.
    """
    s = text
    s = s.replace("−", "-").replace("–", "-").replace("—", "-")
    s = s.replace("·", "*").replace("×", "*").replace("÷", "/")
    s = s.replace("½", "(1/2)").replace("⅓", "(1/3)").replace("¼", "(1/4)")
    s = s.replace("√(", "sqrt(")

    # e^(...) -> exp(...)
    s = re.sub(r"\be\^\(", "exp(", s)

    # Eksponenter med hevede tegn: ² -> ^2, ⁻¹ -> ^(-1)
    def _rep_sup(m: re.Match) -> str:
        val = m.group(0).translate(SUPERSCRIPT_TO_ASCII)
        return f"^({val})" if val.startswith("-") else f"^{val}"

    s = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", _rep_sup, s)

    # Senkede sifre: v₀ -> v_0, ω₀ -> ω_0
    def _rep_sub(m: re.Match) -> str:
        return "_" + m.group(0).translate(SUBSCRIPT_TO_ASCII)

    s = re.sub(r"[₀₁₂₃₄₅₆₇₈₉]+", _rep_sub, s)

    # Sett inn implisitt '*' rundt greske tegn dersom de står rett ved ASCII-bokstaver/tall (f.eks. 2πr, ωt)
    greek_cls = "".join(UNICODE_TO_GREEK.keys())
    s = re.sub(rf"([A-Za-z0-9)])([{greek_cls}])", r"\1*\2", s)
    s = re.sub(rf"([{greek_cls}])([A-Za-z])", r"\1*\2", s)

    for ch, ascii_name in UNICODE_TO_GREEK.items():
        if ch in s:
            s = s.replace(ch, ascii_name)

    return s


def _rewrite_safe_keywords(text: str) -> str:
    for kw, alias in SAFE_KEYWORD_ALIASES.items():
        text = re.sub(rf"\b{kw}\b", alias, text)
    return text


def build_symbol_map(text: str, cache: Dict[str, sp.Symbol]) -> Dict[str, object]:
    """Lager local_dict der alle fysikksymboler er eksplisitte Symbol-objekter (uten kollisjon med E, N, S, I, Q, lambda)."""
    local_dict: Dict[str, object] = dict(RESERVED_FUNCTIONS)
    reverse_alias = {v: k for k, v in SAFE_KEYWORD_ALIASES.items()}
    for token in re.findall(r"\b[A-Za-z_]\w*\b", text):
        if token in RESERVED_FUNCTIONS:
            continue
        real_name = reverse_alias.get(token, token)
        if keyword.iskeyword(real_name) and real_name not in SAFE_KEYWORD_ALIASES:
            continue
        if real_name not in cache:
            cache[real_name] = sp.Symbol(real_name)
        local_dict[token] = cache[real_name]
    return local_dict


def parse_symbolic_expr(text: str, sym_cache: Dict[str, sp.Symbol]) -> sp.Expr:
    """Parser et uttrykk strengt symbolsk (eksakte brøker, ingen flyttall, støtter Unicode)."""
    normalized = normalize_unicode_math(text)
    safe_text = _rewrite_safe_keywords(normalized)
    local_dict = build_symbol_map(safe_text, sym_cache)
    transformations = standard_transformations + (
        convert_xor,
        rationalize,
        implicit_multiplication_application,
    )
    expr = parse_expr(
        safe_text,
        local_dict=local_dict,
        global_dict={
            "__builtins__": {},
            "Symbol": sp.Symbol,
            "Integer": sp.Integer,
            "Rational": sp.Rational,
        },
        transformations=transformations,
        evaluate=True,
    )
    if expr.has(sp.Float):
        expr = sp.nsimplify(expr, rational=True)
    if not is_purely_symbolic(expr):
        raise ValueError(f"Uttrykket '{text}' er ikke rent symbolsk.")
    return expr


def parse_input_block(
    formulas_text: str,
    constants_text: str,
) -> Tuple[List[Tuple[sp.Expr, str]], List[DiffRule], Set[sp.Symbol], Dict[str, sp.Symbol]]:
    """Parser tekstfeltet med ligninger/differensialrelasjoner og konstantlisten."""
    sym_cache: Dict[str, sp.Symbol] = {}
    equations: List[Tuple[sp.Expr, str]] = []
    diff_rules: List[DiffRule] = []
    constants: Set[sp.Symbol] = set()

    norm_consts = normalize_unicode_math(constants_text)
    for raw_c in re.split(r"[,;\s]+", norm_consts.strip()):
        name = raw_c.strip()
        if name and name not in RESERVED_FUNCTIONS:
            if name not in sym_cache:
                sym_cache[name] = sp.Symbol(name)
            constants.add(sym_cache[name])

    for lineno, raw_line in enumerate(formulas_text.splitlines(), start=1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue

        norm_line = normalize_unicode_math(line)
        m = DIFF_LINE_RE.match(norm_line)
        if m:
            dep_name, indep_name, rhs_str, bracket = (g.strip() if g else g for g in m.groups())
            if not re.fullmatch(r"[A-Za-z_]\w*", dep_name) or not re.fullmatch(r"[A-Za-z_]\w*", indep_name):
                raise ValueError(f"Linje {lineno}: Ugyldig variabelnavn i differensialrelasjon '{line}'.")
            if dep_name not in sym_cache:
                sym_cache[dep_name] = sp.Symbol(dep_name)
            if indep_name not in sym_cache:
                sym_cache[indep_name] = sp.Symbol(indep_name)
            dep_sym = sym_cache[dep_name]
            indep_sym = sym_cache[indep_name]
            rhs_expr = parse_symbolic_expr(rhs_str, sym_cache)

            init_indep: Optional[sp.Expr] = None
            init_dep: Optional[sp.Expr] = None
            indefinite = False

            if bracket:
                b = bracket.strip()
                if b.lower() == "indef":
                    indefinite = True
                else:
                    ic = INIT_COND_RE.match(b)
                    if not ic:
                        raise ValueError(
                            f"Linje {lineno}: Ugyldig initialbetingelse '[{b}]'. "
                            f"Bruk f.eks. [{dep_name}(0)={dep_name}_0] eller [indef]."
                        )
                    ic_dep, ic_q0, ic_y0 = (g.strip() for g in ic.groups())
                    if ic_dep != dep_name:
                        raise ValueError(
                            f"Linje {lineno}: Initialbetingelsen må gjelde '{dep_name}', ikke '{ic_dep}'."
                        )
                    init_indep = parse_symbolic_expr(ic_q0, sym_cache)
                    init_dep = parse_symbolic_expr(ic_y0, sym_cache)

            diff_rules.append(
                DiffRule(
                    dep=dep_sym,
                    indep=indep_sym,
                    rhs=rhs_expr,
                    init_indep=init_indep,
                    init_dep=init_dep,
                    indefinite=indefinite,
                    raw_text=line,
                )
            )
            continue

        if "=" not in norm_line:
            raise ValueError(f"Linje {lineno}: Mangler '=' i '{line}'.")
        parts = norm_line.split("=")
        if len(parts) != 2:
            raise ValueError(f"Linje {lineno}: Kun ett '=' per linje støttes ('{line}').")
        lhs = parse_symbolic_expr(parts[0].strip(), sym_cache)
        rhs = parse_symbolic_expr(parts[1].strip(), sym_cache)
        equations.append((lhs - rhs, line))

    return equations, diff_rules, constants, sym_cache
