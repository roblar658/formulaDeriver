"""Forhåndsvalg og automatisk symbolsk verifikasjon for elementær universitetsfysikk."""

from __future__ import annotations

import time
from typing import Dict, List, Optional, Sequence, Tuple

import sympy as sp

from .algebra import canonicalize_zero_expr, is_purely_symbolic
from .engine import SymbolicFormulaEngine
from .models import EngineConfig, FormulaRecord
from .parser import parse_input_block, parse_symbolic_expr

CATEGORIES: List[str] = [
    "Alle",
    "Mekanikk",
    "Elektromagnetisme",
    "Termodynamikk",
    "Bølger & Optikk",
    "Moderne fysikk",
    "Fluidmekanikk",
]

PRESETS: Dict[str, Dict[str, object]] = {
    "[Mekanikk] Kinematikk, Dynamikk & Energi": {
        "category": "Mekanikk",
        "formulas": (
            "# Differensialrelasjoner (bevegelse, kraft, arbeid og effekt)\n"
            "d(v)/d(t) = a  [v(0)=v_0]\n"
            "d(x)/d(t) = v  [x(0)=x_0]\n"
            "d(p)/d(t) = F  [p(0)=p_0]\n"
            "d(W)/d(x) = F  [W(x_0)=0]\n"
            "d(E_k)/d(t) = P\n"
            "\n"
            "# Grunnleggende definisjoner\n"
            "p = m * v\n"
            "E_k = 1/2 * m * v^2\n"
        ),
        "constants": "m, a, x_0, v_0, p_0",
        "config": EngineConfig(max_depth=4, max_ops=22, max_vars=6, max_formulas=200, beam_width=50),
        "expected": [
            ("Fartsligning (integrasjon)", "v = v_0 + a*t"),
            ("Veiligning (dobbel integrasjon)", "x = x_0 + v_0*t + 1/2*a*t^2"),
            ("Newtons 2. lov (derivasjon)", "F = m*a"),
            ("Tidløs veiligning / Torricelli", "v^2 = v_0^2 + 2*a*(x - x_0)"),
            ("Gjennomsnittsfart-ligning", "x = x_0 + (v + v_0)*t/2"),
            ("Kinetisk energi via impuls", "E_k = p^2 / (2*m)"),
            ("Effekt (P = F*v)", "P = F*v"),
            ("Impulsloven (p - p_0 = F*t)", "p = p_0 + F*t"),
            ("Arbeid (W = F*(x - x_0))", "W = F*(x - x_0)"),
            ("Arbeid-energi-teoremet", "W = 1/2*m*v^2 - 1/2*m*v_0^2"),
        ],
    },
    "[Mekanikk] Rotasjonsmekanikk (Dreiemoment, Spinn & Energi)": {
        "category": "Mekanikk",
        "formulas": (
            "# Differensialrelasjoner for rotasjon om fast akse\n"
            "d(omega)/d(t) = alpha  [omega(0)=omega_0]\n"
            "d(theta)/d(t) = omega  [theta(0)=theta_0]\n"
            "d(L_ang)/d(t) = tau\n"
            "d(W)/d(theta) = tau  [W(theta_0)=0]\n"
            "d(E_rot)/d(t) = P\n"
            "\n"
            "# Spinn og rotasjonsenergi\n"
            "L_ang = I_m * omega\n"
            "E_rot = 1/2 * I_m * omega^2\n"
        ),
        "constants": "I_m, alpha, theta_0, omega_0",
        "config": EngineConfig(max_depth=4, max_ops=22, max_vars=6, max_formulas=200, beam_width=50),
        "expected": [
            ("Vinkelfart (integrasjon)", "omega = omega_0 + alpha*t"),
            ("Vinkelutslag (dobbel integrasjon)", "theta = theta_0 + omega_0*t + 1/2*alpha*t^2"),
            ("Rotasjonens 2. lov (derivasjon)", "tau = I_m * alpha"),
            ("Tidløs rotasjonsligning", "omega^2 = omega_0^2 + 2*alpha*(theta - theta_0)"),
            ("Rotasjonseffekt", "P = tau * omega"),
            ("Rotasjonsenergi via spinn", "E_rot = L_ang^2 / (2*I_m)"),
            ("Arbeid-energi for rotasjon", "W = 1/2*I_m*omega^2 - 1/2*I_m*omega_0^2"),
        ],
    },
    "[Mekanikk] Harmonisk oscillator & Fjærenergi": {
        "category": "Mekanikk",
        "formulas": (
            "# Fjærkraft, potensiell energi og bevegelsesrelasjoner\n"
            "d(U)/d(x) = F_s  [U(0)=0]\n"
            "d(x)/d(t) = v\n"
            "d(v)/d(t) = a\n"
            "\n"
            "F_s = k * x\n"
            "E_k = 1/2 * m * v^2\n"
            "E = E_k + U\n"
            "omega^2 = k / m\n"
            "T = 2 * pi / omega\n"
        ),
        "constants": "m, k, E, omega, T",
        "config": EngineConfig(max_depth=4, max_ops=22, max_vars=6, max_formulas=180, beam_width=50),
        "expected": [
            ("Fjærenergi (integrasjon)", "U = 1/2*k*x^2"),
            ("Energibevaring (total mekanisk)", "E = 1/2*m*v^2 + 1/2*k*x^2"),
            ("Bevegelsesligning (derivasjon av E)", "m*a + k*x = 0"),
            ("Harmonisk akselerasjon", "a = -omega^2 * x"),
            ("Svingetid for fjærpendel", "T^2 = 4*pi^2*m/k"),
        ],
    },
    "[Mekanikk] Gravitasjon, Sirkelbevegelse & Keplers 3. lov": {
        "category": "Mekanikk",
        "formulas": (
            "# Gravitasjonspotensial og sentripetalbevegelse\n"
            "d(U)/d(r) = F  [indef]\n"
            "\n"
            "F = G * M * m / r^2\n"
            "F = m * a_c\n"
            "a_c = v^2 / r\n"
            "v = 2 * pi * r / T\n"
        ),
        "constants": "G, M, m",
        "config": EngineConfig(max_depth=3, max_ops=22, max_vars=6, max_formulas=150, beam_width=50),
        "expected": [
            ("Gravitasjonspotensiell energi (integrasjon)", "U = -G*M*m/r"),
            ("Sentripetalkraft", "F = m*v^2/r"),
            ("Sentripetalakselerasjon i bane", "a_c = G*M/r^2"),
            ("Banefart", "v^2 = G*M/r"),
            ("Keplers 3. lov", "T^2 = 4*pi^2*r^3/(G*M)"),
        ],
    },
    "[Mekanikk] Trigonometrisk svingning": {
        "category": "Mekanikk",
        "formulas": (
            "# Harmonisk posisjon som funksjon av tid\n"
            "d(x)/d(t) = v\n"
            "d(v)/d(t) = a\n"
            "\n"
            "x = A * cos(omega * t)\n"
        ),
        "constants": "A, omega",
        "config": EngineConfig(max_depth=3, max_ops=22, max_vars=5, max_formulas=80, beam_width=40),
        "expected": [
            ("Fart (derivasjon)", "v = -A*omega*sin(omega*t)"),
            ("Akselerasjon (dobbel derivasjon)", "a = -A*omega^2*cos(omega*t)"),
            ("Differensialligning (eliminert A)", "a = -omega^2 * x"),
        ],
    },
    "[Elektromagnetisme] Elektrostatikk, Kondensator & Feltenergi": {
        "category": "Elektromagnetisme",
        "formulas": (
            "# Potensial fra elektrisk felt og energi ved opplading av kondensator\n"
            "d(V_el)/d(r) = -E_f  [indef]\n"
            "d(U_E)/d(q) = V_c  [U_E(0)=0]\n"
            "\n"
            "E_f = k_e * Q / r^2\n"
            "F = q_t * E_f\n"
            "V_c = q / C\n"
            "C = eps_0 * A / d\n"
            "V_c = E_p * d\n"
        ),
        "constants": "k_e, Q, q_t, C, eps_0, A, d",
        "config": EngineConfig(max_depth=3, max_ops=22, max_vars=6, max_formulas=150, beam_width=50),
        "expected": [
            ("Coulombs lov", "F = k_e * Q * q_t / r^2"),
            ("Elektrisk potensial (integrasjon)", "V_el = k_e * Q / r"),
            ("Kondensatorenergi via ladning (integrasjon)", "U_E = q^2 / (2*C)"),
            ("Kondensatorenergi via spenning", "U_E = 1/2 * C * V_c^2"),
            ("Kondensatorenergi via ladning og spenning", "U_E = 1/2 * q * V_c"),
            ("Feltenergi i platekondensator", "U_E = 1/2 * eps_0 * A * d * E_p^2"),
        ],
    },
    "[Elektromagnetisme] Elektriske kretser, Effekt & RC-utlading": {
        "category": "Elektromagnetisme",
        "formulas": (
            "# Strømdefinisjon + Kirchhoffs lov og Ohms lov for RC-utladingskrets\n"
            "d(q)/d(t) = I  [q(0)=q_0]\n"
            "\n"
            "V = I * R\n"
            "V_C = q / C\n"
            "V + V_C = 0\n"
            "P = V * I\n"
            "tau = R * C\n"
        ),
        "constants": "R, C, q_0, tau",
        "config": EngineConfig(max_depth=4, max_ops=24, max_vars=6, max_formulas=140, beam_width=45),
        "expected": [
            ("Joule-effekt via strøm", "P = I^2 * R"),
            ("Effekt via spenning", "P = V^2 / R"),
            ("RC-differensialligning (Kirchhoff)", "I = -q / (R * C)"),
            ("Eksponentiell RC-utlading (separabel ODE)", "q = q_0 * exp(-t / (R * C))"),
            ("RC-utlading med tidskonstant tau", "q = q_0 * exp(-t / tau)"),
            ("Strøm under RC-utlading (derivasjon av ODE-løsning)", "I = -q_0 / (R * C) * exp(-t / (R * C))"),
        ],
    },
    "[Elektromagnetisme] Magnetisme, Induksjon & Syklotron": {
        "category": "Elektromagnetisme",
        "formulas": (
            "# Faradays induksjonslov og magnetisk feltenergi i spole\n"
            "d(Phi_B)/d(t) = -emf\n"
            "d(U_B)/d(I) = Phi_B  [U_B(0)=0]\n"
            "d(I)/d(t) = dI_dt\n"
            "\n"
            "Phi_B = L * I\n"
            "F_B = q * v * B\n"
            "F_B = m * v^2 / r\n"
            "omega_c = v / r\n"
            "T_c = 2 * pi / omega_c\n"
        ),
        "constants": "L, q, B, m, v",
        "config": EngineConfig(max_depth=3, max_ops=22, max_vars=6, max_formulas=150, beam_width=50),
        "expected": [
            ("Selvinduksjon / ems i spole (derivasjon)", "emf = -L * dI_dt"),
            ("Magnetisk energi i spole (integrasjon)", "U_B = 1/2 * L * I^2"),
            ("Magnetisk energi via fluks", "U_B = Phi_B^2 / (2 * L)"),
            ("Syklotronradius", "r = m * v / (q * B)"),
            ("Syklotronfrekvens", "omega_c = q * B / m"),
            ("Syklotronperiode", "T_c = 2 * pi * m / (q * B)"),
        ],
    },
    "[Termodynamikk] Ideell gass, Isotermt arbeid, Entropi & Kinetisk gassteori": {
        "category": "Termodynamikk",
        "formulas": (
            "# Isotermt arbeid og entropiendring for ideell gass\n"
            "d(W)/d(V) = P  [W(V_0)=0]\n"
            "d(S)/d(V) = P / T  [S(V_0)=S_0]\n"
            "\n"
            "P * V = n * R * T\n"
            "U_int = 3/2 * n * R * T\n"
            "E_avg = 3/2 * k_B * T\n"
            "E_avg = 1/2 * m * v_rms^2\n"
            "R = N_A * k_B\n"
            "M = N_A * m\n"
        ),
        "constants": "n, R, T, V_0, S_0, k_B, N_A, m, M",
        "config": EngineConfig(max_depth=3, max_ops=24, max_vars=6, max_formulas=150, beam_width=50),
        "expected": [
            ("Isotermt arbeid (logaritmisk integrasjon)", "W = n * R * T * ln(V / V_0)"),
            ("Isoterm entropiendring (integrasjon)", "S - S_0 = n * R * ln(V / V_0)"),
            ("Isoterm arbeid-entropi-relasjon", "W = T * (S - S_0)"),
            ("Indre energi for enatomig gass via PV", "U_int = 3/2 * P * V"),
            ("Rot-middelkvadratfart (molekylmasse)", "v_rms^2 = 3 * k_B * T / m"),
            ("Rot-middelkvadratfart (molar masse)", "v_rms^2 = 3 * R * T / M"),
        ],
    },
    "[Termodynamikk] Adiabatisk prosess, Varmekapasitet & Carnot": {
        "category": "Termodynamikk",
        "formulas": (
            "# Adiabatisk tilstandsligning (separabel ODE) og Carnot-varmemaskin\n"
            "d(P)/d(V) = -gamma * P / V  [P(V_0)=P_0]\n"
            "\n"
            "C_P - C_V = n * R\n"
            "gamma = C_P / C_V\n"
            "W_eng = Q_H - Q_C\n"
            "eta = W_eng / Q_H\n"
            "Q_C / Q_H = T_C / T_H\n"
        ),
        "constants": "gamma, P_0, V_0, n, R, T_H, T_C",
        "config": EngineConfig(max_depth=3, max_ops=24, max_vars=6, max_formulas=140, beam_width=50),
        "expected": [
            ("Adiabatisk tilstandsligning (separabel ODE)", "P * V^gamma = P_0 * V_0^gamma"),
            ("Virkningsgrad via varme", "eta = 1 - Q_C / Q_H"),
            ("Carnot-virkningsgrad", "eta = 1 - T_C / T_H"),
            ("Varmekapasitet C_V via gamma", "C_V = n * R / (gamma - 1)"),
            ("Varmekapasitet C_P via gamma", "C_P = gamma * n * R / (gamma - 1)"),
        ],
    },
    "[Bølger & Optikk] Bølgeligninger & Stående bølger på streng": {
        "category": "Bølger & Optikk",
        "formulas": (
            "# Grunnleggende bølge- og strengrelasjoner (støtter 'lambda' direkte)\n"
            "v = lambda * f\n"
            "omega = 2 * pi * f\n"
            "k_w = 2 * pi / lambda\n"
            "T_p = 1 / f\n"
            "v^2 = F_t / mu\n"
            "L_s = n * lambda / 2\n"
        ),
        "constants": "n, L_s, F_t, mu",
        "config": EngineConfig(max_depth=3, max_ops=22, max_vars=6, max_formulas=140, beam_width=50),
        "expected": [
            ("Fasefart via omega og k", "v = omega / k_w"),
            ("Bølgelengde via periode", "lambda = v * T_p"),
            ("Vinkelfrekvens via periode", "omega = 2 * pi / T_p"),
            ("Bølgetall for stående bølge", "k_w = n * pi / L_s"),
            ("Egenfrekvens på streng (kvadrert)", "f^2 = n^2 * F_t / (4 * L_s^2 * mu)"),
        ],
    },
    "[Moderne fysikk] Fotoner, de Broglie & Spesiell relativitet": {
        "category": "Moderne fysikk",
        "formulas": (
            "# Kvantefysikk og spesiell relativitetsteori\n"
            "E_ph = h * f\n"
            "c = lambda * f\n"
            "p_ph = h / lambda\n"
            "E_rel^2 = p_rel^2 * c^2 + m^2 * c^4\n"
            "E_0 = m * c^2\n"
            "E_rel = gamma * m * c^2\n"
            "p_rel = gamma * m * v\n"
        ),
        "constants": "h, c, m",
        "config": EngineConfig(max_depth=3, max_ops=24, max_vars=6, max_formulas=150, beam_width=50),
        "expected": [
            ("Fotonenergi via bølgelengde", "E_ph = h * c / lambda"),
            ("Fotonenergi-impuls-relasjon", "E_ph = p_ph * c"),
            ("Relativistisk fart via impuls og energi", "v = p_rel * c^2 / E_rel"),
            ("Lorentz-faktor (kvadrert)", "gamma^2 * (c^2 - v^2) = c^2"),
            ("Energi-impuls med hvileenergi", "E_rel^2 = p_rel^2 * c^2 + E_0^2"),
        ],
    },
    "[Moderne fysikk] Radioaktivt henfall & Halveringstid": {
        "category": "Moderne fysikk",
        "formulas": (
            "# Radioaktiv henfallslov (separabel ODE), aktivitet og halveringstid\n"
            "d(N)/d(t) = -k_d * N  [N(0)=N_0]\n"
            "\n"
            "A_act = k_d * N\n"
            "A_0 = k_d * N_0\n"
            "tau_m = 1 / k_d\n"
            "k_d * T_half = ln(2)\n"
        ),
        "constants": "k_d, N_0, A_0, tau_m, T_half",
        "config": EngineConfig(max_depth=3, max_ops=22, max_vars=5, max_formulas=120, beam_width=45),
        "expected": [
            ("Eksponentiell henfallslov (separabel ODE)", "N = N_0 * exp(-k_d * t)"),
            ("Henfall med midlere levetid", "N = N_0 * exp(-t / tau_m)"),
            ("Aktivitet som funksjon av tid", "A_act = A_0 * exp(-k_d * t)"),
            ("Halveringstid via midlere levetid", "T_half = tau_m * ln(2)"),
        ],
    },
    "[Fluidmekanikk] Hydrostatikk, Kontinuitet, Arkimedes & Bernoulli": {
        "category": "Fluidmekanikk",
        "formulas": (
            "# Hydrostatisk trykkgradient og grunnleggende fluidrelasjoner\n"
            "d(P_h)/d(h) = rho * g  [P_h(0)=P_0]\n"
            "\n"
            "Q_vol = A_1 * v_1\n"
            "Q_vol = A_2 * v_2\n"
            "F_opp = rho * V_sub * g\n"
            "m_f = rho * V_sub\n"
            "P_dyn = 1/2 * rho * v^2\n"
            "P_tot = P_h + P_dyn\n"
        ),
        "constants": "rho, g, P_0, Q_vol",
        "config": EngineConfig(max_depth=3, max_ops=22, max_vars=6, max_formulas=120, beam_width=45),
        "expected": [
            ("Hydrostatisk trykk (integrasjon)", "P_h = P_0 + rho * g * h"),
            ("Kontinuitetsligningen", "A_1 * v_1 = A_2 * v_2"),
            ("Arkimedes' lov", "F_opp = m_f * g"),
            ("Bernoullis ligning (totaltrykk)", "P_tot = P_0 + rho * g * h + 1/2 * rho * v^2"),
        ],
    },
}


def verify_expected_formulas(
    engine: SymbolicFormulaEngine,
    expected: Sequence[Tuple[str, str]],
    sym_cache: Dict[str, sp.Symbol],
) -> List[Tuple[str, str, bool, Optional[FormulaRecord]]]:
    """Verifiserer rent symbolsk om forventede fysikklover ble utledet."""
    outcomes = []
    for label, eq_str in expected:
        lhs_s, rhs_s = eq_str.split("=")
        lhs = parse_symbolic_expr(lhs_s.strip(), sym_cache)
        rhs = parse_symbolic_expr(rhs_s.strip(), sym_cache)
        canon = canonicalize_zero_expr(
            lhs - rhs,
            assume_nonzero_symbols=engine.config.assume_nonzero_symbols,
            max_ops=engine.config.max_ops * 2,
            do_factor_check=True,
        )
        matched_rec: Optional[FormulaRecord] = None
        if canon is not None:
            target_key = canon[1]
            for rec in engine.records:
                if rec.key == target_key:
                    matched_rec = rec
                    break
        outcomes.append((label, eq_str, matched_rec is not None, matched_rec))
    return outcomes


def run_physics_selftest(category: Optional[str] = None) -> Tuple[bool, str]:
    """Kjører full symbolsk selvtest på alle forhåndsvalg (eller én valgt kategori)."""
    lines: List[str] = []
    all_passed = True
    total_checked = 0
    total_passed = 0

    for preset_name, data in PRESETS.items():
        if category and category != "Alle" and data.get("category") != category:
            continue
        t0 = time.perf_counter()
        eqs, diffs, consts, sym_cache = parse_input_block(
            str(data["formulas"]), str(data["constants"])
        )
        cfg: EngineConfig = data["config"]  # type: ignore[assignment]
        engine = SymbolicFormulaEngine(cfg)
        records = engine.run(eqs, diffs, consts)
        dt = time.perf_counter() - t0

        float_violations = [r.fid for r in records if not is_purely_symbolic(r.canonical)]
        if float_violations:
            all_passed = False

        outcomes = verify_expected_formulas(engine, data["expected"], sym_cache)  # type: ignore[arg-type]
        lines.append(f"=== {preset_name} ===")
        lines.append(
            f"Utledet {len(records)} unike formler på {dt:.2f} s "
            f"(Aksiom={engine.stats['Aksiom']}, Int={engine.stats['Integrasjon']}, "
            f"Der={engine.stats['Derivasjon']}, Sub={engine.stats['Substitusjon']})"
        )
        if float_violations:
            lines.append(f"  [FEIL] Fant flyttall i: {float_violations}")
        else:
            lines.append("  [OK] 100 % symbolsk verifisert (0 flyttall).")

        for label, eq_str, ok, rec in outcomes:
            total_checked += 1
            if ok and rec is not None:
                total_passed += 1
                lines.append(
                    f"  [OK]   {label}: {eq_str}  -->  {rec.fid}: {rec.display_str} "
                    f"[{rec.method}, dybde {rec.depth}]"
                )
            else:
                all_passed = False
                lines.append(f"  [FEIL] {label}: {eq_str} ble ikke funnet!")
        lines.append("")

    scope = f"kategori '{category}'" if (category and category != "Alle") else "alle universitetsfag"
    lines.append(f"Totalt bestått ({scope}): {total_passed}/{total_checked} fysikklover.")
    return all_passed, "\n".join(lines)


def run_classical_mechanics_selftest() -> Tuple[bool, str]:
    """Bakoverkompatibel hjelpefunksjon som tester alle klassisk mekanikk-forhåndsvalg."""
    return run_physics_selftest(category="Mekanikk")
