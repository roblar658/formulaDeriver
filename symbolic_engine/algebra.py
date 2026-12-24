"""Strengt symbolske algebraiske hjelpefunksjoner, parentesfaktorisering og kanonisering."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

import sympy as sp

from .models import DISPLAY_PRIORITY


def is_purely_symbolic(expr: sp.Expr) -> bool:
    """Returnerer True kun dersom uttrykket ikke inneholder flyttall eller udefinerte størrelser."""
    return not expr.has(sp.Float, sp.oo, -sp.oo, sp.zoo, sp.nan, sp.I)


def _split_term_power(term: sp.Expr, sym: sp.Symbol) -> Tuple[Optional[sp.Expr], int]:
    """
    Sjekker i O(antall faktorer) om et ledd er på formen coeff * sym**k (k in {0, 1, 2})
    der coeff er helt uavhengig av sym. Returnerer (None, -1) hvis sym inngår på annen måte.
    """
    if sym not in term.free_symbols:
        return term, 0
    if term == sym:
        return sp.Integer(1), 1
    if isinstance(term, sp.Pow):
        if term.base == sym and term.exp.is_Integer and int(term.exp) in (1, 2):
            return sp.Integer(1), int(term.exp)
        return None, -1
    if isinstance(term, sp.Mul):
        deg = 0
        other_factors: List[sp.Expr] = []
        for f in term.args:
            if sym not in f.free_symbols:
                other_factors.append(f)
            elif f == sym:
                deg += 1
            elif isinstance(f, sp.Pow) and f.base == sym and f.exp.is_Integer and int(f.exp) in (1, 2):
                deg += int(f.exp)
            else:
                return None, -1
            if deg > 2:
                return None, -1
        if deg in (1, 2):
            coeff = sp.Mul(*other_factors) if other_factors else sp.Integer(1)
            return coeff, deg
    return None, -1


def solve_linear(expr: sp.Expr, sym: sp.Symbol) -> Optional[sp.Expr]:
    """Eksakt og rask løsning dersom expr == A*sym + B der A, B er uavhengige av sym."""
    if sym not in expr.free_symbols:
        return None
    a_terms: List[sp.Expr] = []
    b_terms: List[sp.Expr] = []
    for t in sp.Add.make_args(expr):
        coeff, deg = _split_term_power(t, sym)
        if deg == 0 and coeff is not None:
            b_terms.append(coeff)
        elif deg == 1 and coeff is not None:
            a_terms.append(coeff)
        else:
            return None
    if not a_terms:
        return None
    a = sp.Add(*a_terms)
    if a == 0:
        return None
    b = sp.Add(*b_terms) if b_terms else sp.Integer(0)
    sol = -b / a
    return sol if is_purely_symbolic(sol) else None


def solve_pure_power(expr: sp.Expr, sym: sp.Symbol, power: int) -> Optional[sp.Expr]:
    """Løser for sym**power dersom sym kun opptrer som en ren potens sym**power."""
    if power != 2 or sym not in expr.free_symbols:
        return None
    a_terms: List[sp.Expr] = []
    b_terms: List[sp.Expr] = []
    for t in sp.Add.make_args(expr):
        coeff, deg = _split_term_power(t, sym)
        if deg == 0 and coeff is not None:
            b_terms.append(coeff)
        elif deg == 2 and coeff is not None:
            a_terms.append(coeff)
        else:
            return None
    if not a_terms:
        return None
    a = sp.Add(*a_terms)
    if a == 0:
        return None
    b = sp.Add(*b_terms) if b_terms else sp.Integer(0)
    sol = -b / a
    return sol if is_purely_symbolic(sol) else None


def precompute_solutions(expr: sp.Expr) -> Tuple[Dict[sp.Symbol, sp.Expr], Dict[sp.Symbol, sp.Expr]]:
    """Forhåndskalkulerer alle eksakte lineære og rene 2.-potens-isoleringer i ett raskt sveip."""
    lin_sols: Dict[sp.Symbol, sp.Expr] = {}
    sq_sols: Dict[sp.Symbol, sp.Expr] = {}
    terms = sp.Add.make_args(expr)
    for sym in expr.free_symbols:
        a1: List[sp.Expr] = []
        a2: List[sp.Expr] = []
        b: List[sp.Expr] = []
        valid = True
        for t in terms:
            coeff, deg = _split_term_power(t, sym)
            if deg == 0 and coeff is not None:
                b.append(coeff)
            elif deg == 1 and coeff is not None:
                a1.append(coeff)
            elif deg == 2 and coeff is not None:
                a2.append(coeff)
            else:
                valid = False
                break
        if not valid:
            continue
        if a1 and not a2:
            a_expr = sp.Add(*a1)
            if a_expr != 0:
                sol = -sp.Add(*b) / a_expr if b else sp.Integer(0)
                if is_purely_symbolic(sol):
                    lin_sols[sym] = sol
        elif a2 and not a1:
            a_expr = sp.Add(*a2)
            if a_expr != 0:
                sol = -sp.Add(*b) / a_expr if b else sp.Integer(0)
                if is_purely_symbolic(sol):
                    sq_sols[sym] = sol
    return lin_sols, sq_sols


def _normalize_sign(expr: sp.Expr) -> sp.Expr:
    """Velger deterministisk fortegn uavhengig av hvordan uttrykket ble utledet."""
    terms = sp.Add.make_args(expr)
    first_term = min(terms, key=lambda t: str(t.as_coeff_Mul()[1]))
    c, _ = first_term.as_coeff_Mul()
    if c.is_Number and c < 0:
        return sp.expand(-expr)
    return expr


def _strip_scalar(expr: sp.Expr) -> Tuple[sp.Expr, sp.Expr]:
    """Returnerer (skalarfaktor, primitivt uttrykk med positivt ledende fortegn)."""
    expanded = sp.expand(expr)
    terms = sp.Add.make_args(expanded)
    if not terms:
        return sp.Integer(1), expanded
    coeffs = [t.as_coeff_Mul()[0] for t in terms]
    if all(c.is_Rational for c in coeffs):
        lcm_den = sp.Integer(1)
        for c in coeffs:
            lcm_den = sp.ilcm(lcm_den, c.q)
        scaled = sp.expand(expanded * lcm_den) if lcm_den != 1 else expanded
        s_terms = sp.Add.make_args(scaled)
        gcd_num = sp.Integer(0)
        for t in s_terms:
            gcd_num = sp.igcd(gcd_num, abs(t.as_coeff_Mul()[0].p))
        prim = sp.expand(scaled / gcd_num) if gcd_num > 1 else scaled
        scalar = sp.Rational(gcd_num, lcm_den)
    else:
        scalar, prim = sp.Integer(1), expanded

    norm = _normalize_sign(prim)
    if norm != prim:
        scalar = -scalar
    return scalar, norm


def extract_group_solutions(expr: sp.Expr) -> Dict[str, Tuple[sp.Expr, sp.Expr]]:
    """
    Finner parentesfaktoriserte deluttrykk (f.eks. (x - x_0), a*(x - x_0), (ln(V) - ln(V_0)), (theta - theta_0))
    som kan isoleres rent algebraisk fra expr = 0.
    """
    groups: Dict[str, Tuple[sp.Expr, sp.Expr]] = {}
    terms = sp.Add.make_args(expr)
    if len(terms) < 3 or len(terms) > 8:
        return groups

    for sym in expr.free_symbols:
        with_sym: List[sp.Expr] = []
        without_sym: List[sp.Expr] = []
        for t in terms:
            if sym in t.free_symbols:
                with_sym.append(t)
            else:
                without_sym.append(t)
        if len(with_sym) < 2 or not without_sym:
            continue

        grouped_part = sp.Add(*with_sym)
        rest_part = sp.Add(*without_sym)

        try:
            factored = sp.factor_terms(grouped_part)
        except Exception:
            continue

        if not isinstance(factored, sp.Mul):
            continue

        add_factors = [f for f in factored.args if isinstance(f, sp.Add)]
        other_factors = [f for f in factored.args if not isinstance(f, sp.Add)]
        if len(add_factors) != 1 or not other_factors:
            continue

        paren_expr = add_factors[0]
        if len(paren_expr.free_symbols) < 2:
            continue

        c_p, norm_paren = _strip_scalar(paren_expr)
        coeff_outside = sp.Mul(*other_factors) * c_p
        if coeff_outside == 0:
            continue

        if not (norm_paren.free_symbols & rest_part.free_symbols):
            sol_paren = -rest_part / coeff_outside
            if is_purely_symbolic(sol_paren):
                gkey = sp.srepr(norm_paren)
                if gkey not in groups:
                    groups[gkey] = (norm_paren, sol_paren)

        sym_outside = [f for f in other_factors if f.is_Symbol]
        for s_out in sym_outside:
            block = sp.expand(s_out * norm_paren)
            rem_coeff = coeff_outside / s_out
            if rem_coeff == 0 or (block.free_symbols & rest_part.free_symbols):
                continue
            sol_block = -rest_part / rem_coeff
            if is_purely_symbolic(sol_block):
                bkey = sp.srepr(block)
                if bkey not in groups:
                    groups[bkey] = (block, sol_block)

    return groups


def _strip_common_monomial_and_scalar(
    num: sp.Expr,
    assume_nonzero_symbols: bool,
) -> Optional[sp.Expr]:
    """
    Fjerner felles rasjonal skalarfaktor, felles enkeltvariabel-faktorer og felles exp(...)-faktorer
    uten kostbar multivariat faktorisering.
    """
    terms = sp.Add.make_args(num)
    if not terms:
        return None

    if assume_nonzero_symbols:
        if len(terms) == 1:
            return None
        common_syms = set(terms[0].free_symbols)
        for t in terms[1:]:
            common_syms &= t.free_symbols
            if not common_syms:
                break
        for sym in list(common_syms):
            min_pow = None
            for t in terms:
                p = t.as_coeff_exponent(sym)[1]
                if not (p.is_Integer and p > 0):
                    min_pow = None
                    break
                if min_pow is None or p < min_pow:
                    min_pow = p
            if min_pow is not None and min_pow > 0:
                num = sp.expand(num / (sym**min_pow))
                terms = sp.Add.make_args(num)

        if num.has(sp.exp) and len(terms) > 1:
            def _exp_factors(t: sp.Expr) -> Set[sp.Expr]:
                return {f for f in sp.Mul.make_args(t) if isinstance(f, sp.exp)}
            common_exps = _exp_factors(terms[0])
            for t in terms[1:]:
                common_exps &= _exp_factors(t)
                if not common_exps:
                    break
            for ef in common_exps:
                num = sp.expand(num / ef)
                terms = sp.Add.make_args(num)

    coeffs = [t.as_coeff_Mul()[0] for t in terms]
    if all(c.is_Rational for c in coeffs):
        lcm_den = sp.Integer(1)
        for c in coeffs:
            lcm_den = sp.ilcm(lcm_den, c.q)
        if lcm_den != 1:
            num = sp.expand(num * lcm_den)
            terms = sp.Add.make_args(num)
            coeffs = [t.as_coeff_Mul()[0] for t in terms]
        gcd_num = sp.Integer(0)
        for c in coeffs:
            gcd_num = sp.igcd(gcd_num, abs(c.p))
        if gcd_num > 1:
            num = sp.expand(num / gcd_num)
    else:
        try:
            _cont, prim = sp.primitive(num)
            num = sp.expand(prim)
        except Exception:
            pass

    return num


def _clear_denominators_fast(expr: sp.Expr) -> sp.Expr:
    """Setter på fellesnevner kun når det finnes negative tall- eller symboleksponenter."""
    if expr.has(sp.Pow):
        for p in expr.atoms(sp.Pow):
            if not p.exp.is_Integer and p.base.is_Mul:
                expr = sp.expand_power_base(expr, force=True)
                break
    has_neg_pow = any(
        isinstance(p, sp.Pow)
        and (
            (p.exp.is_Number and p.exp < 0)
            or (not p.exp.is_Number and p.exp.could_extract_minus_sign())
        )
        for p in expr.atoms(sp.Pow)
    )
    if not has_neg_pow:
        return sp.expand(expr)
    combined = sp.together(expr)
    num, _den = sp.fraction(combined)
    return sp.expand(num)


def canonicalize_zero_expr(
    expr: sp.Expr,
    assume_nonzero_symbols: bool,
    max_ops: int,
    known_keys: Optional[Set[str]] = None,
    do_factor_check: bool = False,
) -> Optional[Tuple[sp.Expr, str]]:
    """
    Kanoniserer E = 0 til en unik nullform.
    Støtter polynomer, brøker, trigonometri, logaritmer (ln(a/b) == ln(a) - ln(b)) og eksponentialfunksjoner.
    """
    if expr is None or not is_purely_symbolic(expr):
        return None
    if sp.count_ops(expr) > max_ops * 5:
        return None

    try:
        if expr.has(sp.log):
            expr = sp.expand_log(expr, force=True)
        num = _clear_denominators_fast(expr)
        if num.has(sp.log):
            num = sp.expand(sp.expand_log(num, force=True))
        if num.has(sp.exp):
            num = num.replace(sp.exp, lambda arg: sp.exp(sp.cancel(arg)))
            num = sp.expand(num)
        if (num.has(sp.sin) and num.has(sp.cos)) or num.has(sp.tan):
            num = sp.expand(sp.trigsimp(num))
    except Exception:
        return None

    if not is_purely_symbolic(num):
        return None
    if num == 0 or num.is_Number or len(num.free_symbols) < 2:
        return None
    if sp.count_ops(num) > max_ops * 3:
        return None

    stripped = _strip_common_monomial_and_scalar(num, assume_nonzero_symbols)
    if stripped is None or stripped == 0 or stripped.is_Number or len(stripped.free_symbols) < 2:
        return None
    num = stripped

    if do_factor_check and sp.count_ops(num) <= max_ops * 2 and not num.has(sp.log, sp.exp):
        try:
            _coeff, factors = sp.factor_list(num)
            kept: List[sp.Expr] = []
            for fac, _exp in factors:
                if not fac.free_symbols:
                    continue
                if assume_nonzero_symbols and fac.is_Symbol:
                    continue
                kept.append(fac)
            if not kept:
                return None
            if known_keys and len(kept) > 1:
                for fac in kept:
                    sub = canonicalize_zero_expr(
                        fac, assume_nonzero_symbols, max_ops, known_keys=None, do_factor_check=False
                    )
                    if sub and sub[1] in known_keys:
                        return None
            num = sp.expand(sp.Mul(*kept))
            stripped2 = _strip_common_monomial_and_scalar(num, assume_nonzero_symbols)
            if stripped2 is None:
                return None
            num = stripped2
        except Exception:
            pass

    if num == 0 or num.is_Number or len(num.free_symbols) < 2:
        return None

    combined = _normalize_sign(num)
    if not is_purely_symbolic(combined):
        return None

    key = sp.srepr(combined)
    return combined, key


def choose_display_equation(
    expr: sp.Expr,
    constants: Set[sp.Symbol],
    linear_sols: Optional[Dict[sp.Symbol, sp.Expr]] = None,
    square_sols: Optional[Dict[sp.Symbol, sp.Expr]] = None,
) -> sp.Eq:
    """Velger en naturlig lærebokform LHS = RHS for kanonisk uttrykk expr = 0."""
    priority_map = {name: idx for idx, name in enumerate(DISPLAY_PRIORITY)}

    def rank(sym: sp.Symbol) -> Tuple[int, int, str]:
        is_const = 1 if sym in constants else 0
        prio = priority_map.get(sym.name, len(DISPLAY_PRIORITY) + 10)
        return (is_const, prio, sym.name)

    ordered_syms = sorted(expr.free_symbols, key=rank)
    if linear_sols is None or square_sols is None:
        linear_sols, square_sols = precompute_solutions(expr)

    def _pretty_rhs(rhs: sp.Expr) -> sp.Expr:
        try:
            cand = sp.factor_terms(rhs)
            if cand.has(sp.log):
                def _combine_pure_log_add(sub: sp.Expr) -> sp.Expr:
                    if isinstance(sub, sp.Add) and len(sub.args) == 2:
                        a, b = sub.args
                        if (
                            isinstance(a, sp.log)
                            and isinstance(b, sp.Mul)
                            and b.args[0] == -1
                            and len(b.args) == 2
                            and isinstance(b.args[1], sp.log)
                        ):
                            return sp.log(a.args[0] / b.args[1].args[0])
                        if (
                            isinstance(b, sp.log)
                            and isinstance(a, sp.Mul)
                            and a.args[0] == -1
                            and len(a.args) == 2
                            and isinstance(a.args[1], sp.log)
                        ):
                            return sp.log(b.args[0] / a.args[1].args[0])
                    return sub

                cand = cand.replace(lambda e: isinstance(e, sp.Add), _combine_pure_log_add)
            return cand if sp.count_ops(cand) <= sp.count_ops(rhs) + 1 else rhs
        except Exception:
            return rhs

    for sym in ordered_syms:
        if sym in constants:
            continue
        lin = linear_sols.get(sym)
        if lin is not None:
            return sp.Eq(sym, _pretty_rhs(lin))
        sq = square_sols.get(sym)
        if sq is not None:
            return sp.Eq(sym**2, _pretty_rhs(sq))

    for sym in ordered_syms:
        lin = linear_sols.get(sym)
        if lin is not None:
            return sp.Eq(sym, _pretty_rhs(lin))

    return sp.Eq(expr, sp.Integer(0))


def eq_to_readable_str(eq: sp.Eq) -> str:
    """Formaterer SymPy-ligning til lesbar tekst (med ^ for eksponent og ln for log)."""
    return f"{eq.lhs} = {eq.rhs}".replace("**", "^").replace("log(", "ln(")
