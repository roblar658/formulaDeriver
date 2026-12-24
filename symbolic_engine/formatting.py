"""Moderne formelformatering: lærebok-LaTeX, pen Unicode-visning og HTML-eksport."""

from __future__ import annotations

import html
import re
from typing import Dict, Sequence, TYPE_CHECKING

import sympy as sp

if TYPE_CHECKING:
    from .models import FormulaRecord

GREEK_LATEX: Dict[str, str] = {
    "alpha": r"\alpha",
    "beta": r"\beta",
    "gamma": r"\gamma",
    "delta": r"\delta",
    "Delta": r"\Delta",
    "eps": r"\varepsilon",
    "epsilon": r"\varepsilon",
    "eta": r"\eta",
    "theta": r"\theta",
    "lambda": r"\lambda",
    "lam": r"\lambda",
    "mu": r"\mu",
    "nu": r"\nu",
    "pi": r"\pi",
    "rho": r"\rho",
    "sigma": r"\sigma",
    "tau": r"\tau",
    "phi": r"\phi",
    "Phi": r"\Phi",
    "omega": r"\omega",
    "Omega": r"\Omega",
}

GREEK_UNICODE: Dict[str, str] = {
    "alpha": "α",
    "beta": "β",
    "gamma": "γ",
    "delta": "δ",
    "Delta": "Δ",
    "eps": "ε",
    "epsilon": "ε",
    "eta": "η",
    "theta": "θ",
    "lambda": "λ",
    "lam": "λ",
    "mu": "μ",
    "nu": "ν",
    "pi": "π",
    "rho": "ρ",
    "sigma": "σ",
    "tau": "τ",
    "phi": "φ",
    "Phi": "Φ",
    "omega": "ω",
    "Omega": "Ω",
}

SUBSCRIPT_DIGITS = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
SUPERSCRIPT_CHARS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def symbol_to_latex(sym: sp.Symbol) -> str:
    """Konverterer et SymPy-symbol til pen lærebok-LaTeX (kompatibel med matplotlib mathtext)."""
    name = sym.name
    if name == "dI_dt":
        return r"\frac{dI}{dt}"
    if name == "emf":
        return r"\mathcal{E}"
    if name in GREEK_LATEX:
        return GREEK_LATEX[name]
    if "_" in name:
        base, sub = name.split("_", 1)
        base_tex = GREEK_LATEX.get(base, base)
        if len(sub) > 1 and sub.isalpha():
            sub_tex = r"\mathrm{" + sub + "}"
        else:
            sub_tex = GREEK_LATEX.get(sub, sub)
        return f"{base_tex}_{{{sub_tex}}}"
    return name


def symbol_to_unicode(name: str) -> str:
    """Konverterer et fysikksymbol til pen Unicode (f.eks. omega_0 -> ω₀, eps_0 -> ε₀)."""
    if name == "dI_dt":
        return "dI/dt"
    if name == "emf":
        return "ℰ"
    if name in GREEK_UNICODE:
        return GREEK_UNICODE[name]
    if "_" in name:
        base, sub = name.split("_", 1)
        base_u = GREEK_UNICODE.get(base, base)
        if sub.isdigit():
            return f"{base_u}{sub.translate(SUBSCRIPT_DIGITS)}"
        sub_u = GREEK_UNICODE.get(sub, sub)
        return f"{base_u}_{sub_u}"
    return name


def expr_to_latex(obj: sp.Basic) -> str:
    """Genererer ren lærebok-LaTeX som både MathJax og matplotlib mathtext gjengir feilfritt."""
    syms = obj.free_symbols if hasattr(obj, "free_symbols") else set()
    sym_names = {s: symbol_to_latex(s) for s in syms}
    raw = sp.latex(obj, symbol_names=sym_names)
    raw = re.sub(r"\\log\b", r"\\ln", raw)
    raw = raw.replace(r"\operatorname{", r"\mathrm{")
    raw = raw.replace(r"\text{", r"\mathrm{")
    return raw


def _format_unicode_expr(expr: sp.Expr) -> str:
    """Gjør en SymPy-streng om til ryddig, moderne énlinjes Unicode-matematikk."""
    s = str(expr)
    # 1. log(...) -> ln(...)
    s = re.sub(r"\blog\(", "ln(", s)
    # 2. exp(...) -> e^(...)
    s = re.sub(r"\bexp\(", "e^(", s)
    # 3. sqrt(...) -> √(...)
    s = re.sub(r"\bsqrt\(", "√(", s)

    # 4. Eksponenter: **2 -> ², **(-1) -> ⁻¹, **(-gamma) -> ^(-gamma), **gamma -> ^gamma
    def _rep_pow(m: re.Match) -> str:
        exp_txt = m.group(1)
        inner = exp_txt[1:-1] if exp_txt.startswith("(") and exp_txt.endswith(")") else exp_txt
        if re.fullmatch(r"-?\d+", inner):
            return inner.translate(SUPERSCRIPT_CHARS)
        return f"^{exp_txt}"

    s = re.sub(r"\*\*(\([^()]+\)|-?\d+|[A-Za-z_]\w*)", _rep_pow, s)
    s = s.replace("**", "^")

    # 5. Erstatt fysikksymboler med Unicode (unngå funksjonsnavn ln, sin, cos, tan)
    protected = {"ln", "sin", "cos", "tan", "e"}

    def _rep_token(m: re.Match) -> str:
        tok = m.group(0)
        if tok in protected:
            return tok
        return symbol_to_unicode(tok)

    s = re.sub(r"\b[A-Za-z_]\w*\b", _rep_token, s)

    # 6. Multiplikasjonspunkt og pent minustegn
    s = s.replace("*", "·")
    s = s.replace(" - ", " − ")
    s = re.sub(r"(?<=\()-(?=[A-Za-z0-9α-ωΑ-Ωℰ√])", "−", s)
    s = re.sub(r"^-(?=[A-Za-z0-9α-ωΑ-Ωℰ√])", "−", s)
    return s


def eq_to_unicode_str(eq: sp.Eq) -> str:
    """Formaterer SymPy-ligning til moderne, lettlest Unicode (for tabell og kopiering)."""
    return f"{_format_unicode_expr(eq.lhs)} = {_format_unicode_expr(eq.rhs)}"


def export_records_html(records: Sequence["FormulaRecord"], title: str = "Symbolsk formelsamling") -> str:
    """Genererer en moderne, utskriftsklar HTML-side med MathJax-rendrede formler og søkefelt."""
    rows_html = []
    badge_class = {
        "Aksiom": "badge-axiom",
        "Integrasjon": "badge-int",
        "Derivasjon": "badge-der",
        "Substitusjon": "badge-sub",
    }
    for rec in records:
        tex = html.escape(expr_to_latex(rec.display_eq))
        uni = html.escape(eq_to_unicode_str(rec.display_eq))
        note = html.escape(rec.note)
        bcls = badge_class.get(rec.method, "badge-sub")
        rows_html.append(
            f'<tr data-search="{uni.lower()} {note.lower()} {rec.method.lower()}">'
            f'<td class="fid">{html.escape(rec.fid)}</td>'
            f'<td class="formula">\({tex}\)<div class="uni-fallback">{uni}</div></td>'
            f'<td><span class="badge {bcls}">{html.escape(rec.method)}</span></td>'
            f'<td class="num">{rec.depth}</td>'
            f'<td class="note">{note}</td>'
            f"</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="no">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<script>
window.MathJax = {{
  tex: {{ inlineMath: [['\\(', '\\)']] }},
  startup: {{
    ready: () => {{
      MathJax.startup.defaultReady();
      document.body.classList.add('mj-ready');
    }}
  }}
}};
</script>
<script async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
<style>
  :root {{ --bg:#f5f7fa; --card:#ffffff; --text:#1e293b; --muted:#64748b; --border:#e2e8f0; --accent:#2563eb; }}
  body {{ font-family: "Segoe UI", system-ui, -apple-system, sans-serif; background:var(--bg); color:var(--text); margin:0; padding:32px 20px; }}
  .wrap {{ max-width:1100px; margin:0 auto; }}
  h1 {{ margin:0 0 6px; font-size:24px; }}
  .sub {{ color:var(--muted); margin:0 0 20px; font-size:14px; }}
  .search {{ width:100%; max-width:420px; padding:10px 14px; border:1px solid var(--border); border-radius:8px; font-size:14px; margin-bottom:16px; }}
  table {{ width:100%; border-collapse:collapse; background:var(--card); border-radius:12px; overflow:hidden; box-shadow:0 2px 12px rgba(15,23,42,0.06); }}
  th, td {{ padding:12px 14px; border-bottom:1px solid var(--border); text-align:left; vertical-align:middle; }}
  th {{ background:#f8fafc; font-size:12px; text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }}
  .fid {{ font-weight:600; color:var(--muted); width:54px; }}
  .formula {{ font-size:17px; }}
  .uni-fallback {{ font-size:13px; color:var(--muted); margin-top:4px; }}
  body.mj-ready .uni-fallback {{ display:none; }}
  .num {{ text-align:center; width:64px; color:var(--muted); }}
  .note {{ font-size:13px; color:var(--muted); }}
  .badge {{ display:inline-block; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:600; }}
  .badge-axiom {{ background:#e0f2fe; color:#0369a1; }}
  .badge-int {{ background:#dcfce7; color:#15803d; }}
  .badge-der {{ background:#fef3c7; color:#b45309; }}
  .badge-sub {{ background:#ede9fe; color:#6d28d9; }}
  @media print {{ .search {{ display:none; }} body {{ background:#fff; padding:0; }} }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{html.escape(title)}</h1>
  <p class="sub">Utledet rent symbolsk ({len(records)} unike formler, 0 flyttall).</p>
  <input class="search" type="search" placeholder="Filtrer formler, variabler eller metode..." oninput="filterRows(this.value)">
  <table>
    <thead><tr><th>ID</th><th>Formel</th><th>Metode</th><th>Dybde</th><th>Opprinnelse</th></tr></thead>
    <tbody id="tbody">{"".join(rows_html)}</tbody>
  </table>
</div>
<script>
function filterRows(q) {{
  q = q.trim().toLowerCase();
  for (const tr of document.querySelectorAll('#tbody tr')) {{
    tr.style.display = (!q || tr.dataset.search.includes(q)) ? '' : 'none';
  }}
}}
</script>
</body>
</html>
"""
