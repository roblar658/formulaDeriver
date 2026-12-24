"""Symbolsk utledningsmotor (integrasjon, separable ODE-er, derivasjon, substitusjon og parentesfaktorisering)."""

from __future__ import annotations

import threading
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

import sympy as sp

from .algebra import (
    canonicalize_zero_expr,
    choose_display_equation,
    eq_to_readable_str,
    extract_group_solutions,
    is_purely_symbolic,
    precompute_solutions,
)
from .formatting import eq_to_unicode_str, expr_to_latex
from .models import DiffRule, EngineConfig, FormulaRecord


class SymbolicFormulaEngine:
    def __init__(self, config: EngineConfig) -> None:
        self.config = config
        self.records: List[FormulaRecord] = []
        self.by_id: Dict[str, FormulaRecord] = {}
        self.known_keys: Set[str] = set()
        self.diff_rules: List[DiffRule] = []
        self.constants: Set[sp.Symbol] = set()
        self.stats: Dict[str, int] = {
            "Aksiom": 0,
            "Integrasjon": 0,
            "Derivasjon": 0,
            "Substitusjon": 0,
        }

    def _make_record(
        self,
        canonical: sp.Expr,
        key: str,
        method: str,
        depth: int,
        parents: Tuple[str, ...],
        note: str,
    ) -> FormulaRecord:
        lin_sols, sq_sols = precompute_solutions(canonical)
        group_sols = extract_group_solutions(canonical) if self.config.use_parenthesis_factoring else {}
        eq = choose_display_equation(
            canonical, self.constants, linear_sols=lin_sols, square_sols=sq_sols
        )
        fid = f"F{len(self.records) + 1}"
        return FormulaRecord(
            fid=fid,
            canonical=canonical,
            key=key,
            display_eq=eq,
            display_str=eq_to_readable_str(eq),
            unicode_str=eq_to_unicode_str(eq),
            latex_str=expr_to_latex(eq),
            method=method,
            depth=depth,
            parents=parents,
            note=note,
            symbols=frozenset(canonical.free_symbols),
            ops=int(sp.count_ops(canonical)),
            linear_sols=lin_sols,
            square_sols=sq_sols,
            group_sols=group_sols,
        )

    def _register(
        self,
        canonical: sp.Expr,
        key: str,
        method: str,
        depth: int,
        parents: Tuple[str, ...],
        note: str,
    ) -> Optional[FormulaRecord]:
        if key in self.known_keys:
            return None
        rec = self._make_record(canonical, key, method, depth, parents, note)
        self.known_keys.add(key)
        self.records.append(rec)
        self.by_id[rec.fid] = rec
        self.stats[method] = self.stats.get(method, 0) + 1
        return rec

    def run(
        self,
        equations: Sequence[Tuple[sp.Expr, str]],
        diff_rules: Sequence[DiffRule],
        constants: Set[sp.Symbol],
        cancel_event: Optional[threading.Event] = None,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> List[FormulaRecord]:
        self.records.clear()
        self.by_id.clear()
        self.known_keys.clear()
        self.diff_rules = list(diff_rules)
        self.constants = set(constants)
        for k in self.stats:
            self.stats[k] = 0

        diff_by_indep: Dict[sp.Symbol, Dict[sp.Symbol, sp.Expr]] = {}
        for r in self.diff_rules:
            diff_by_indep.setdefault(r.indep, {})[r.dep] = r.rhs

        group_index: Dict[str, List[FormulaRecord]] = {}

        def index_record(rec: FormulaRecord) -> None:
            for gkey in rec.group_sols:
                group_index.setdefault(gkey, []).append(rec)

        frontier: List[FormulaRecord] = []
        for expr, raw_text in equations:
            res = canonicalize_zero_expr(
                expr,
                assume_nonzero_symbols=self.config.assume_nonzero_symbols,
                max_ops=self.config.max_ops * 2,
                known_keys=self.known_keys,
                do_factor_check=True,
            )
            if res is None:
                continue
            rec = self._register(res[0], res[1], "Aksiom", 0, (), f"Inndata: {raw_text}")
            if rec:
                index_record(rec)
                frontier.append(rec)

        integrated_pairs: Set[Tuple[int, str]] = set()
        method_rank = {"Aksiom": 0, "Integrasjon": 0, "Derivasjon": 0, "Substitusjon": 1}

        for depth in range(1, self.config.max_depth + 1):
            if cancel_event and cancel_event.is_set():
                break
            if len(self.records) >= self.config.max_formulas:
                break
            if progress_cb:
                progress_cb(
                    f"Dybde {depth}/{self.config.max_depth} – {len(self.records)} formler funnet..."
                )

            candidates: Dict[str, Tuple[sp.Expr, str, Tuple[str, ...], str, int, int, int]] = {}
            remaining_slots = self.config.max_formulas - len(self.records)
            level_budget = min(remaining_slots, max(self.config.beam_width, 20))

            def add_candidate(
                raw_expr: sp.Expr,
                method: str,
                parents: Tuple[str, ...],
                note: str,
                tier: int = 2,
                factor_check: bool = False,
            ) -> None:
                res = canonicalize_zero_expr(
                    raw_expr,
                    assume_nonzero_symbols=self.config.assume_nonzero_symbols,
                    max_ops=self.config.max_ops,
                    known_keys=self.known_keys,
                    do_factor_check=factor_check,
                )
                if res is None:
                    return
                canon, key = res
                if key in self.known_keys:
                    return
                nvars = len(canon.free_symbols)
                ops = int(sp.count_ops(canon))
                if nvars > self.config.max_vars or ops > self.config.max_ops:
                    return
                prev = candidates.get(key)
                if prev is None or tier < prev[4]:
                    candidates[key] = (canon, method, parents, note, tier, nvars, ops)

            # 1) SYMBOLSK INTEGRASJON (direkte + separable 1. ordens ODE-er)
            if self.config.use_integration and self.diff_rules:
                for r_idx, rule in enumerate(self.diff_rules):
                    if cancel_event and cancel_event.is_set():
                        break
                    allowed_direct = self.constants | {rule.indep}
                    allowed_sep = allowed_direct | {rule.dep}

                    if depth == 1 and rule.rhs.free_symbols <= allowed_sep:
                        sig = (r_idx, sp.srepr(rule.rhs))
                        if sig not in integrated_pairs:
                            integrated_pairs.add(sig)
                            for int_eq, desc in self._try_integrate(rule, rule.rhs, rule.raw_text):
                                add_candidate(int_eq, "Integrasjon", (), desc, tier=0)

                    rhs_unknowns = rule.rhs.free_symbols - allowed_sep
                    if len(rhs_unknowns) == 1:
                        target_sym = next(iter(rhs_unknowns))
                        for rec in frontier:
                            isolated = rec.linear_sols.get(target_sym)
                            if isolated is None:
                                continue
                            if isolated.free_symbols <= allowed_sep:
                                expr_sub = sp.cancel(rule.rhs.subs(target_sym, isolated))
                                if not is_purely_symbolic(expr_sub):
                                    continue
                                if not (expr_sub.free_symbols <= allowed_sep):
                                    continue
                                sig = (r_idx, sp.srepr(expr_sub))
                                if sig in integrated_pairs:
                                    continue
                                integrated_pairs.add(sig)
                                src_label = f"d({rule.dep})/d({rule.indep}) = {expr_sub} (fra {rec.fid})"
                                for int_eq, desc in self._try_integrate(rule, expr_sub, src_label):
                                    add_candidate(int_eq, "Integrasjon", (rec.fid,), desc, tier=0)

            # 2) SYMBOLSK DERIVASJON (kjerneregelen – både kanonisk og eksplisitt form ved exp/log)
            if self.config.use_differentiation and diff_by_indep:
                for rec in frontier:
                    if cancel_event and cancel_event.is_set():
                        break
                    for indep, dep_map in diff_by_indep.items():
                        if not self._can_differentiate(rec.symbols, indep, dep_map):
                            continue
                        forms_to_diff = [rec.canonical]
                        if rec.canonical.has(sp.exp, sp.log) and rec.display_eq.lhs.is_Symbol:
                            explicit_form = rec.display_eq.lhs - rec.display_eq.rhs
                            if explicit_form != rec.canonical:
                                forms_to_diff.append(explicit_form)

                        for form_expr in forms_to_diff:
                            total_deriv = sp.diff(form_expr, indep)
                            for sym in rec.symbols:
                                if sym == indep or sym in self.constants:
                                    continue
                                if sym in dep_map:
                                    total_deriv += sp.diff(form_expr, sym) * dep_map[sym]
                            if total_deriv != 0:
                                add_candidate(
                                    total_deriv,
                                    "Derivasjon",
                                    (rec.fid,),
                                    f"Deriverte {rec.fid} mhp. {indep} (kjerneregelen)",
                                    tier=0,
                                    factor_check=True,
                                )

            # 3a) PARENTESFAKTORISERT SUBSTITUSJON
            if self.config.use_substitution and self.config.use_parenthesis_factoring and frontier:
                frontier_ids = {r.fid for r in frontier}
                for r1 in frontier:
                    if cancel_event and cancel_event.is_set():
                        break
                    for gkey, (g_expr, sol1) in r1.group_sols.items():
                        for r2 in group_index.get(gkey, ()):
                            if r1.fid == r2.fid:
                                continue
                            if r2.fid in frontier_ids and r2.fid < r1.fid:
                                continue
                            sol2 = r2.group_sols[gkey][1]
                            add_candidate(
                                sol1 - sol2,
                                "Substitusjon",
                                (r1.fid, r2.fid),
                                f"Eliminerte parentesfaktor ({g_expr}) ved å likestille {r1.fid} og {r2.fid}",
                                tier=1,
                            )

            # 3b) STANDARD SYMBOLSK SUBSTITUSJON & ELIMINASJON
            if self.config.use_substitution and frontier:
                frontier_ids = {r.fid for r in frontier}
                pair_tasks: List[Tuple[Tuple[int, int, int, int], FormulaRecord, FormulaRecord, sp.Symbol, int]] = []

                for r1 in frontier:
                    m1 = method_rank.get(r1.method, 1)
                    for r2 in self.records:
                        if r1.fid == r2.fid:
                            continue
                        if r2.fid in frontier_ids and r2.fid < r1.fid:
                            continue
                        ops_sum = r1.ops + r2.ops
                        if ops_sum > self.config.max_ops * 2:
                            continue
                        shared = r1.symbols & r2.symbols
                        if not shared:
                            continue
                        union_n = len(r1.symbols | r2.symbols) - 1
                        if union_n > self.config.max_vars:
                            continue
                        m2 = method_rank.get(r2.method, 1)
                        pair_tier = 1 + m1 + m2
                        for sym in shared:
                            can_lin = (sym in r1.linear_sols) or (sym in r2.linear_sols)
                            can_sq = (sym in r1.square_sols) and (sym in r2.square_sols)
                            can_res = (not can_lin and not can_sq and union_n <= 5 and ops_sum <= 16)
                            if not (can_lin or can_sq or can_res):
                                continue
                            score = (pair_tier, union_n, ops_sum, r1.depth + r2.depth)
                            pair_tasks.append((score, r1, r2, sym, pair_tier))

                pair_tasks.sort(key=lambda item: (item[0], item[1].fid, item[2].fid, item[3].name))
                max_tasks = 220
                for _score, r1, r2, sym, pair_tier in pair_tasks[:max_tasks]:
                    if cancel_event and cancel_event.is_set():
                        break
                    for elim_expr, desc, used_res in self._eliminate_symbol(r1, r2, sym):
                        add_candidate(
                            elim_expr,
                            "Substitusjon",
                            (r1.fid, r2.fid),
                            desc,
                            tier=pair_tier,
                            factor_check=used_res,
                        )

            if not candidates:
                break

            ranked = sorted(
                candidates.items(),
                key=lambda item: (item[1][4], item[1][5], item[1][6], item[0]),
            )

            next_frontier: List[FormulaRecord] = []
            for key, (canon, method, parents, note, tier, _nvars, _ops) in ranked:
                if len(self.records) >= self.config.max_formulas:
                    break
                if tier >= 2 and len(next_frontier) >= level_budget:
                    continue
                rec = self._register(canon, key, method, depth, parents, note)
                if rec:
                    index_record(rec)
                    next_frontier.append(rec)

            frontier = next_frontier
            if not frontier:
                break

        return self.records

    def _can_differentiate(
        self,
        symbols: frozenset,
        indep: sp.Symbol,
        dep_map: Dict[sp.Symbol, sp.Expr],
    ) -> bool:
        has_varying = False
        for sym in symbols:
            if sym == indep or sym in dep_map:
                has_varying = True
            elif sym in self.constants:
                continue
            else:
                return False
        return has_varying

    def _try_integrate(
        self, rule: DiffRule, integrand: sp.Expr, src_label: str
    ) -> List[Tuple[sp.Expr, str]]:
        """
        Integrerer enten direkte (når integrand er uavhengig av rule.dep)
        eller som separabel 1. ordens ODE (dY/dq = c * f(Y) * g(q)).
        """
        outputs: List[Tuple[sp.Expr, str]] = []

        if rule.dep not in integrand.free_symbols:
            try:
                antideriv = sp.integrate(integrand, rule.indep)
            except Exception:
                return outputs
            if antideriv.has(sp.Integral) or not is_purely_symbolic(antideriv):
                return outputs

            if rule.indefinite:
                outputs.append((rule.dep - antideriv, f"Integrerte {src_label} mhp. {rule.indep}"))
                return outputs

            if rule.init_indep is not None and rule.init_dep is not None:
                try:
                    at_q0 = antideriv.subs(rule.indep, rule.init_indep)
                except Exception:
                    return outputs
                if not is_purely_symbolic(at_q0):
                    return outputs
                outputs.append(
                    (
                        (rule.dep - rule.init_dep) - (antideriv - at_q0),
                        f"Integrerte {src_label} mhp. {rule.indep}",
                    )
                )
                return outputs

            at_zero = antideriv.subs(rule.indep, 0)
            if is_purely_symbolic(at_zero):
                outputs.append(
                    (rule.dep - (antideriv - at_zero), f"Integrerte {src_label} mhp. {rule.indep}")
                )
            else:
                outputs.append((rule.dep - antideriv, f"Integrerte {src_label} mhp. {rule.indep}"))
            return outputs

        try:
            sep = sp.separatevars(integrand, symbols=(rule.dep, rule.indep), dict=True)
        except Exception:
            return outputs
        if not sep or rule.dep not in sep:
            return outputs

        f_y = sep[rule.dep]
        g_q = sep.get("coeff", sp.Integer(1)) * sep.get(rule.indep, sp.Integer(1))
        if f_y == 0 or rule.indep in f_y.free_symbols or rule.dep in g_q.free_symbols:
            return outputs

        try:
            F_y = sp.integrate(sp.Integer(1) / f_y, rule.dep)
            G_q = sp.integrate(g_q, rule.indep)
        except Exception:
            return outputs
        if F_y.has(sp.Integral) or G_q.has(sp.Integral):
            return outputs
        if not (is_purely_symbolic(F_y) and is_purely_symbolic(G_q)):
            return outputs

        if rule.init_indep is not None and rule.init_dep is not None:
            try:
                F_y0 = F_y.subs(rule.dep, rule.init_dep)
                G_q0 = G_q.subs(rule.indep, rule.init_indep)
            except Exception:
                return outputs
            if not (is_purely_symbolic(F_y0) and is_purely_symbolic(G_q0)):
                return outputs

            delta_G = sp.expand(G_q - G_q0)
            if F_y == sp.log(rule.dep):
                if delta_G.has(sp.log):
                    exp_rhs = sp.exp(sp.logcombine(delta_G, force=True))
                else:
                    exp_rhs = sp.exp(sp.cancel(delta_G))
                if is_purely_symbolic(exp_rhs):
                    outputs.append(
                        (
                            rule.dep - rule.init_dep * exp_rhs,
                            f"Løste separabel ODE {src_label} symbolsk",
                        )
                    )
            else:
                outputs.append(
                    (
                        (F_y - F_y0) - delta_G,
                        f"Løste separabel ODE {src_label} symbolsk",
                    )
                )
        elif rule.indefinite:
            outputs.append((F_y - G_q, f"Løste separabel ODE {src_label} symbolsk"))

        return outputs

    def _eliminate_symbol(
        self,
        r1: FormulaRecord,
        r2: FormulaRecord,
        sym: sp.Symbol,
    ) -> List[Tuple[sp.Expr, str, bool]]:
        results: List[Tuple[sp.Expr, str, bool]] = []

        sol1 = r1.linear_sols.get(sym)
        if sol1 is not None:
            sub = r2.canonical.subs(sym, sol1)
            results.append(
                (sub, f"Eliminerte {sym} (substituerte fra {r1.fid} inn i {r2.fid})", False)
            )
            return results

        sol2 = r2.linear_sols.get(sym)
        if sol2 is not None:
            sub = r1.canonical.subs(sym, sol2)
            results.append(
                (sub, f"Eliminerte {sym} (substituerte fra {r2.fid} inn i {r1.fid})", False)
            )
            return results

        sq1 = r1.square_sols.get(sym)
        sq2 = r2.square_sols.get(sym)
        if sq1 is not None and sq2 is not None:
            results.append(
                (sq1 - sq2, f"Eliminerte {sym}^2 (likestilte {r1.fid} og {r2.fid})", False)
            )
            return results

        if (
            len(r1.symbols | r2.symbols) <= 5
            and r1.ops + r2.ops <= 16
            and r1.canonical.is_polynomial(sym)
            and r2.canonical.is_polynomial(sym)
        ):
            try:
                p1 = sp.Poly(r1.canonical, sym)
                p2 = sp.Poly(r2.canonical, sym)
                if 1 <= p1.degree() <= 2 and 1 <= p2.degree() <= 2:
                    res = sp.resultant(p1, p2, sym)
                    if res != 0 and is_purely_symbolic(res):
                        results.append(
                            (
                                res,
                                f"Eliminerte {sym} (algebraisk resultant av {r1.fid} og {r2.fid})",
                                True,
                            )
                        )
            except Exception:
                pass
        return results

    def build_proof_chain(self, fid: str) -> List[FormulaRecord]:
        """Returnerer ordnet avledningskjede fra aksiomer til valgt formel."""
        visited: Set[str] = set()
        order: List[FormulaRecord] = []

        def dfs(curr_id: str) -> None:
            if curr_id in visited or curr_id not in self.by_id:
                return
            visited.add(curr_id)
            rec = self.by_id[curr_id]
            for pid in rec.parents:
                dfs(pid)
            order.append(rec)

        dfs(fid)
        return order
