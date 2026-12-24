"""Moderne og brukervennlig Tkinter GUI for Symbolsk Formelutleder."""

from __future__ import annotations

import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from typing import Dict, List, Optional, Tuple

import sympy as sp

from symbolic_engine import (
    CATEGORIES,
    EngineConfig,
    FormulaRecord,
    PRESETS,
    SymbolicFormulaEngine,
    eq_to_readable_str,
    eq_to_unicode_str,
    export_records_html,
    expr_to_latex,
    is_purely_symbolic,
    parse_input_block,
    run_physics_selftest,
    symbol_to_unicode,
    verify_expected_formulas,
)
from .renderer import MathImageRenderer

THEMES: Dict[str, Dict[str, str]] = {
    "light": {
        "bg": "#F1F5F9",
        "surface": "#FFFFFF",
        "surface_alt": "#F8FAFC",
        "border": "#CBD5E1",
        "fg": "#0F172A",
        "muted": "#64748B",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "accent_fg": "#FFFFFF",
        "select_bg": "#DBEAFE",
        "select_fg": "#1E3A8A",
        "pill_bg": "#E2E8F0",
        "pill_fg": "#1E293B",
        "pill_active_bg": "#2563EB",
        "pill_active_fg": "#FFFFFF",
        "row_axiom": "#EFF6FF",
        "row_int": "#ECFDF5",
        "row_der": "#FFFBEB",
        "row_sub": "#FFFFFF",
        "badge_axiom_bg": "#DBEAFE",
        "badge_axiom_fg": "#1D4ED8",
        "badge_int_bg": "#D1FAE5",
        "badge_int_fg": "#047857",
        "badge_der_bg": "#FEF3C7",
        "badge_der_fg": "#B45309",
        "badge_sub_bg": "#EDE9FE",
        "badge_sub_fg": "#6D28D9",
        "math_bg": "#FFFFFF",
        "math_fg": "#0F172A",
    },
    "dark": {
        "bg": "#0F172A",
        "surface": "#1E293B",
        "surface_alt": "#162032",
        "border": "#334155",
        "fg": "#F1F5F9",
        "muted": "#94A3B8",
        "accent": "#3B82F6",
        "accent_hover": "#2563EB",
        "accent_fg": "#FFFFFF",
        "select_bg": "#1D4ED8",
        "select_fg": "#FFFFFF",
        "pill_bg": "#334155",
        "pill_fg": "#E2E8F0",
        "pill_active_bg": "#3B82F6",
        "pill_active_fg": "#FFFFFF",
        "row_axiom": "#172554",
        "row_int": "#064E3B",
        "row_der": "#451A03",
        "row_sub": "#1E293B",
        "badge_axiom_bg": "#1E3A8A",
        "badge_axiom_fg": "#BFDBFE",
        "badge_int_bg": "#065F46",
        "badge_int_fg": "#A7F3D0",
        "badge_der_bg": "#78350F",
        "badge_der_fg": "#FDE68A",
        "badge_sub_bg": "#4C1D95",
        "badge_sub_fg": "#DDD6FE",
        "math_bg": "#1E293B",
        "math_fg": "#F8FAFC",
    },
}

QUICK_INSERT_ITEMS: List[Tuple[str, str]] = [
    ("d(y)/d(t)", "d(y)/d(t) = expr  [y(0)=y_0]\n"),
    ("[indef]", "  [indef]"),
    ("π", "π"),
    ("ω", "ω"),
    ("α", "α"),
    ("θ", "θ"),
    ("λ", "λ"),
    ("γ", "γ"),
    ("ρ", "ρ"),
    ("η", "η"),
    ("τ", "τ"),
    ("ε₀", "ε₀"),
    ("²", "²"),
    ("ln()", "ln()"),
    ("exp()", "exp()"),
    ("√()", "√()"),
]


class SymbolicFormulaApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Symbolsk Formelutleder – Universitetsfysikk")
        self.geometry("1250x760")
        self.minsize(1020, 640)

        self.theme_name = "light"
        self.theme = THEMES[self.theme_name]
        self.renderer = MathImageRenderer()

        self.engine: Optional[SymbolicFormulaEngine] = None
        self.records: List[FormulaRecord] = []
        self.filtered_records: List[FormulaRecord] = []
        self.worker_thread: Optional[threading.Thread] = None
        self.cancel_event = threading.Event()
        self.sort_reverse: Dict[str, bool] = {}

        # Tilstand for aktiv formelvisning og variabel-isolasjon
        self.current_record: Optional[FormulaRecord] = None
        self.active_isolated_var: Optional[str] = None
        self.current_latex_lines: List[str] = []
        self.current_unicode_lines: List[str] = []
        self.current_ascii_lines: List[str] = []
        self.zoom_pct: int = 100
        self._photo_ref = None  # Holder referanse til tk.PhotoImage så den ikke GC-es
        self._proof_step_fids: List[str] = []
        self._method_buttons: Dict[str, tk.Button] = {}
        self._var_pill_buttons: Dict[str, tk.Button] = {}
        self._quick_buttons: List[tk.Button] = []

        self.style = ttk.Style(self)
        if "clam" in self.style.theme_names():
            self.style.theme_use("clam")

        self._build_ui()
        self._apply_theme()
        self._bind_shortcuts()
        self._update_preset_choices()

    # ------------------------------------------------------------------
    # Grensesnittbygging
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        # 1) Toppmeny / Header
        self.header = tk.Frame(self, padx=12, pady=8)
        self.header.pack(fill=tk.X)

        title_box = tk.Frame(self.header)
        title_box.pack(side=tk.LEFT, padx=(0, 14))
        self.lbl_app_title = tk.Label(
            title_box, text="∑ Symbolsk Formelutleder", font=("Segoe UI", 12, "bold")
        )
        self.lbl_app_title.pack(anchor=tk.W)
        self.lbl_app_sub = tk.Label(
            title_box, text="100 % symbolsk • Integrasjon, ODE, derivasjon & substitusjon", font=("Segoe UI", 8)
        )
        self.lbl_app_sub.pack(anchor=tk.W)
        self._title_box = title_box

        ctrl = tk.Frame(self.header)
        ctrl.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._ctrl_frame = ctrl

        self.lbl_cat = tk.Label(ctrl, text="Fag:", font=("Segoe UI", 9, "bold"))
        self.lbl_cat.pack(side=tk.LEFT, padx=(0, 4))
        self.category_var = tk.StringVar(value="Alle")
        self.cat_box = ttk.Combobox(
            ctrl, textvariable=self.category_var, values=CATEGORIES, state="readonly", width=15
        )
        self.cat_box.pack(side=tk.LEFT, padx=(0, 8))
        self.cat_box.bind("<<ComboboxSelected>>", lambda _e: self._update_preset_choices())

        self.lbl_preset = tk.Label(ctrl, text="Mal:", font=("Segoe UI", 9, "bold"))
        self.lbl_preset.pack(side=tk.LEFT, padx=(0, 4))
        self.preset_var = tk.StringVar()
        self.preset_box = ttk.Combobox(
            ctrl, textvariable=self.preset_var, values=list(PRESETS.keys()), state="readonly", width=40
        )
        self.preset_box.pack(side=tk.LEFT, padx=(0, 8))
        self.preset_box.bind("<<ComboboxSelected>>", lambda _e: self._load_preset(self.preset_var.get()))

        self.btn_run = tk.Button(
            ctrl,
            text="▶ Utled formler",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self._start_derivation,
        )
        self.btn_run.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_stop = tk.Button(
            ctrl,
            text="■ Stopp",
            font=("Segoe UI", 9),
            relief=tk.FLAT,
            padx=9,
            pady=5,
            state=tk.DISABLED,
            command=self._stop_derivation,
        )
        self.btn_stop.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_test = tk.Button(
            ctrl,
            text="✓ Test fag",
            font=("Segoe UI", 9),
            relief=tk.FLAT,
            padx=9,
            pady=5,
            cursor="hand2",
            command=self._start_selftest,
        )
        self.btn_test.pack(side=tk.LEFT, padx=(0, 5))

        # Høyre side av header: eksport og tema
        self.btn_theme = tk.Button(
            self.header,
            text="☾ Mørk",
            font=("Segoe UI", 9),
            relief=tk.FLAT,
            padx=9,
            pady=5,
            cursor="hand2",
            command=self._toggle_theme,
        )
        self.btn_theme.pack(side=tk.RIGHT, padx=(5, 0))

        self.btn_export = tk.Button(
            self.header,
            text="⬇ Eksporter",
            font=("Segoe UI", 9),
            relief=tk.FLAT,
            padx=9,
            pady=5,
            cursor="hand2",
            command=self._export_results,
        )
        self.btn_export.pack(side=tk.RIGHT, padx=(5, 0))

        # 2) Hovedinnhold (delt venstre / høyre)
        self.paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        self.paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=(2, 6))

        # --- VENSTRE PANEL: Inndata ---
        self.left_panel = tk.Frame(self.paned, padx=8, pady=8)
        self.paned.add(self.left_panel, weight=2)

        self.lbl_in_title = tk.Label(
            self.left_panel, text="Formler og differensialrelasjoner", font=("Segoe UI", 10, "bold")
        )
        self.lbl_in_title.pack(anchor=tk.W)
        self.lbl_in_hint = tk.Label(
            self.left_panel,
            text="Støtter både vanlig syntaks (v^2, omega) og Unicode (v², ω₀, λ, π). Ctrl+Enter kjører.",
            font=("Segoe UI", 8),
        )
        self.lbl_in_hint.pack(anchor=tk.W, pady=(0, 5))

        # Hurtiginnsetting av symboler og maler
        self.quick_bar = tk.Frame(self.left_panel)
        self.quick_bar.pack(fill=tk.X, pady=(0, 5))
        for idx, (label, insert_txt) in enumerate(QUICK_INSERT_ITEMS):
            row = 0 if idx < 8 else 1
            col = idx if idx < 8 else idx - 8
            btn = tk.Button(
                self.quick_bar,
                text=label,
                font=("Segoe UI", 8),
                relief=tk.FLAT,
                padx=5,
                pady=2,
                cursor="hand2",
                command=lambda t=insert_txt: self._insert_snippet(t),
            )
            btn.grid(row=row, column=col, padx=2, pady=2, sticky=tk.EW)
            self._quick_buttons.append(btn)
        for c in range(8):
            self.quick_bar.columnconfigure(c, weight=1)

        self.txt_formulas = ScrolledText(
            self.left_panel,
            height=13,
            font=("Consolas", 10),
            undo=True,
            relief=tk.FLAT,
            borderwidth=1,
            padx=8,
            pady=6,
        )
        self.txt_formulas.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        self.lbl_const = tk.Label(
            self.left_panel,
            text="Konstanter (deriveres til 0 og holdes faste ved integrasjon):",
            font=("Segoe UI", 9, "bold"),
        )
        self.lbl_const.pack(anchor=tk.W)
        self.entry_constants = tk.Entry(
            self.left_panel, font=("Consolas", 10), relief=tk.FLAT, borderwidth=1
        )
        self.entry_constants.pack(fill=tk.X, ipady=4, pady=(2, 8))

        # Innstillinger-kort
        self.cfg_card = tk.Frame(self.left_panel, padx=8, pady=8, highlightthickness=1)
        self.cfg_card.pack(fill=tk.X)

        self.lbl_cfg_title = tk.Label(
            self.cfg_card, text="Utledningsinnstillinger (strengt symbolsk)", font=("Segoe UI", 9, "bold")
        )
        self.lbl_cfg_title.pack(anchor=tk.W, pady=(0, 4))

        self.grid_cfg = tk.Frame(self.cfg_card)
        self.grid_cfg.pack(fill=tk.X)

        self.var_depth = tk.IntVar(value=4)
        self.var_ops = tk.IntVar(value=24)
        self.var_vars = tk.IntVar(value=6)
        self.var_max = tk.IntVar(value=200)

        self._spin_labels: List[tk.Label] = []
        self._add_spin(self.grid_cfg, "Maks dybde:", self.var_depth, 1, 6, 0, 0)
        self._add_spin(self.grid_cfg, "Maks ops:", self.var_ops, 6, 60, 0, 2)
        self._add_spin(self.grid_cfg, "Maks variabler:", self.var_vars, 2, 12, 1, 0)
        self._add_spin(self.grid_cfg, "Maks formler:", self.var_max, 10, 1000, 1, 2)

        self.chk_frame = tk.Frame(self.cfg_card)
        self.chk_frame.pack(fill=tk.X, pady=(6, 0))

        self.var_use_int = tk.BooleanVar(value=True)
        self.var_use_der = tk.BooleanVar(value=True)
        self.var_use_sub = tk.BooleanVar(value=True)
        self.var_paren = tk.BooleanVar(value=True)
        self.var_nonzero = tk.BooleanVar(value=True)

        ttk.Checkbutton(self.chk_frame, text="Integrasjon / ODE", variable=self.var_use_int).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 8)
        )
        ttk.Checkbutton(self.chk_frame, text="Derivasjon", variable=self.var_use_der).grid(
            row=0, column=1, sticky=tk.W, padx=(0, 8)
        )
        ttk.Checkbutton(self.chk_frame, text="Substitusjon", variable=self.var_use_sub).grid(
            row=0, column=2, sticky=tk.W
        )
        ttk.Checkbutton(
            self.chk_frame,
            text="Parentesfaktorisering (f.eks. (x − x₀), ln(V/V₀))",
            variable=self.var_paren,
        ).grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=(4, 0))
        ttk.Checkbutton(
            self.chk_frame,
            text="Anta variabler ≠ 0 (fjern trivielle faktorer)",
            variable=self.var_nonzero,
        ).grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=(2, 0))

        # --- HØYRE PANEL: Resultater & Moderne Formelvisning ---
        self.right_panel = tk.Frame(self.paned, padx=8, pady=8)
        self.paned.add(self.right_panel, weight=3)

        # Søk og klikkbare metode-piller
        self.filter_bar = tk.Frame(self.right_panel)
        self.filter_bar.pack(fill=tk.X, pady=(0, 6))

        self.lbl_search = tk.Label(self.filter_bar, text="🔍", font=("Segoe UI", 10))
        self.lbl_search.pack(side=tk.LEFT, padx=(0, 4))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._refresh_table())
        self.entry_search = tk.Entry(
            self.filter_bar, textvariable=self.search_var, font=("Segoe UI", 9), width=22, relief=tk.FLAT, borderwidth=1
        )
        self.entry_search.pack(side=tk.LEFT, ipady=3, padx=(0, 10))

        self.method_filter_var = tk.StringVar(value="Alle")
        self.method_pill_frame = tk.Frame(self.filter_bar)
        self.method_pill_frame.pack(side=tk.LEFT)
        for m in ("Alle", "Aksiom", "Integrasjon", "Derivasjon", "Substitusjon"):
            btn = tk.Button(
                self.method_pill_frame,
                text=m,
                font=("Segoe UI", 8, "bold"),
                relief=tk.FLAT,
                padx=8,
                pady=3,
                cursor="hand2",
                command=lambda val=m: self._set_method_filter(val),
            )
            btn.pack(side=tk.LEFT, padx=2)
            self._method_buttons[m] = btn

        self.lbl_count = tk.Label(self.filter_bar, text="0 formler", font=("Segoe UI", 9, "bold"))
        self.lbl_count.pack(side=tk.RIGHT)

        # Vertikal deling: tabell øverst, moderne formelvisning nederst
        self.vpaned = ttk.PanedWindow(self.right_panel, orient=tk.VERTICAL)
        self.vpaned.pack(fill=tk.BOTH, expand=True)

        # Tabell med pene Unicode-formler
        self.tbl_frame = tk.Frame(self.vpaned)
        self.vpaned.add(self.tbl_frame, weight=3)

        cols = ("fid", "formula", "method", "depth", "nvars")
        self.tree = ttk.Treeview(self.tbl_frame, columns=cols, show="headings", selectmode="browse")
        headers = {
            "fid": ("ID", 54),
            "formula": ("Utledet formel", 430),
            "method": ("Metode", 104),
            "depth": ("Dybde", 58),
            "nvars": ("Var.", 50),
        }
        for col, (title, width) in headers.items():
            self.tree.heading(col, text=title, command=lambda c=col: self._sort_tree(c))
            self.tree.column(
                col,
                width=width,
                anchor=tk.W if col in ("fid", "formula", "method") else tk.CENTER,
            )

        vsb = ttk.Scrollbar(self.tbl_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind("<<TreeviewSelect>>", self._on_select_formula)

        # Faner nederst
        self.notebook = ttk.Notebook(self.vpaned)
        self.vpaned.add(self.notebook, weight=3)

        # --- FANE 1: Moderne rendret formelkort + 1-klikks variabelisolasjon ---
        self.tab_viewer = tk.Frame(self.notebook, padx=10, pady=8)
        self.notebook.add(self.tab_viewer, text="  Formelvisning & Isoler variabel  ")

        # Topplinje på formelkortet (metadata + zoom + kopier/lagre)
        self.viewer_top = tk.Frame(self.tab_viewer)
        self.viewer_top.pack(fill=tk.X, pady=(0, 6))

        self.lbl_badge = tk.Label(
            self.viewer_top, text="Klar", font=("Segoe UI", 8, "bold"), padx=8, pady=2
        )
        self.lbl_badge.pack(side=tk.LEFT, padx=(0, 8))

        self.lbl_origin = tk.Label(
            self.viewer_top,
            text="Velg en formel i tabellen for å se rendret matematikk.",
            font=("Segoe UI", 9),
        )
        self.lbl_origin.pack(side=tk.LEFT, fill=tk.X, expand=True, anchor=tk.W)

        self.btn_zoom_out = tk.Button(
            self.viewer_top, text="−", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, width=2, cursor="hand2",
            command=lambda: self._change_zoom(-15),
        )
        self.btn_zoom_out.pack(side=tk.RIGHT, padx=1)
        self.lbl_zoom = tk.Label(self.viewer_top, text="100%", font=("Segoe UI", 8), width=5)
        self.lbl_zoom.pack(side=tk.RIGHT, padx=2)
        self.btn_zoom_in = tk.Button(
            self.viewer_top, text="+", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, width=2, cursor="hand2",
            command=lambda: self._change_zoom(15),
        )
        self.btn_zoom_in.pack(side=tk.RIGHT, padx=1)

        # Klikkbare variabelpiller for øyeblikkelig isolasjon
        self.var_bar_wrap = tk.Frame(self.tab_viewer)
        self.var_bar_wrap.pack(fill=tk.X, pady=(0, 6))
        self.lbl_iso_hint = tk.Label(
            self.var_bar_wrap, text="Isoler for:", font=("Segoe UI", 9, "bold")
        )
        self.lbl_iso_hint.pack(side=tk.LEFT, padx=(0, 6))
        self.var_pills_frame = tk.Frame(self.var_bar_wrap)
        self.var_pills_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Selve formelkortet (Canvas med scrollbars for store formler)
        self.math_card = tk.Frame(self.tab_viewer, highlightthickness=1)
        self.math_card.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        self.math_canvas = tk.Canvas(self.math_card, height=130, highlightthickness=0, bd=0)
        self.math_hbar = ttk.Scrollbar(self.math_card, orient=tk.HORIZONTAL, command=self.math_canvas.xview)
        self.math_vbar = ttk.Scrollbar(self.math_card, orient=tk.VERTICAL, command=self.math_canvas.yview)
        self.math_canvas.configure(xscrollcommand=self.math_hbar.set, yscrollcommand=self.math_vbar.set)

        self.math_canvas.grid(row=0, column=0, sticky="nsew")
        self.math_vbar.grid(row=0, column=1, sticky="ns")
        self.math_hbar.grid(row=1, column=0, sticky="ew")
        self.math_card.rowconfigure(0, weight=1)
        self.math_card.columnconfigure(0, weight=1)

        self.math_inner = tk.Frame(self.math_canvas)
        self.math_window_id = self.math_canvas.create_window((0, 0), window=self.math_inner, anchor="center")
        self.lbl_math_display = tk.Label(
            self.math_inner,
            text="Trykk «▶ Utled formler» for å starte symbolsk utledning",
            font=("Segoe UI", 12),
            justify=tk.CENTER,
            padx=16,
            pady=14,
        )
        self.lbl_math_display.pack(expand=True)
        self.math_canvas.bind("<Configure>", self._center_math_display)
        self.math_inner.bind("<Configure>", self._center_math_display)

        # Handlingslinje under formelkortet (Kopier LaTeX / Unicode / Inndata / PNG + LaTeX-linje)
        self.action_bar = tk.Frame(self.tab_viewer)
        self.action_bar.pack(fill=tk.X)

        self.btn_copy_latex = tk.Button(
            self.action_bar, text="Kopier LaTeX", font=("Segoe UI", 8, "bold"), relief=tk.FLAT,
            padx=9, pady=4, cursor="hand2", command=self._copy_latex,
        )
        self.btn_copy_latex.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_copy_uni = tk.Button(
            self.action_bar, text="Kopier Unicode", font=("Segoe UI", 8), relief=tk.FLAT,
            padx=9, pady=4, cursor="hand2", command=self._copy_unicode,
        )
        self.btn_copy_uni.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_copy_ascii = tk.Button(
            self.action_bar, text="Kopier inndata", font=("Segoe UI", 8), relief=tk.FLAT,
            padx=9, pady=4, cursor="hand2", command=self._copy_ascii,
        )
        self.btn_copy_ascii.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_save_png = tk.Button(
            self.action_bar, text="Lagre PNG", font=("Segoe UI", 8), relief=tk.FLAT,
            padx=9, pady=4, cursor="hand2", command=self._save_formula_png,
        )
        self.btn_save_png.pack(side=tk.LEFT, padx=(0, 10))
        if not self.renderer.available:
            self.btn_save_png.configure(state=tk.DISABLED)

        self.latex_preview_var = tk.StringVar(value="")
        self.entry_latex_preview = tk.Entry(
            self.action_bar,
            textvariable=self.latex_preview_var,
            font=("Consolas", 9),
            state="readonly",
            relief=tk.FLAT,
            borderwidth=1,
        )
        self.entry_latex_preview.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3)

        # --- FANE 2: Klikkbart Utledningsbevis ---
        self.tab_proof = tk.Frame(self.notebook, padx=10, pady=8)
        self.notebook.add(self.tab_proof, text="  Utledningsbevis  ")

        self.lbl_proof_hint = tk.Label(
            self.tab_proof,
            text="Dobbelklikk på et steg i beviset for å hoppe direkte til den formelen:",
            font=("Segoe UI", 9),
        )
        self.lbl_proof_hint.pack(anchor=tk.W, pady=(0, 6))

        proof_cols = ("step", "fid", "formula", "method", "detail")
        self.proof_tree = ttk.Treeview(self.tab_proof, columns=proof_cols, show="headings", selectmode="browse")
        p_headers = {
            "step": ("#", 34),
            "fid": ("ID", 52),
            "formula": ("Formel", 260),
            "method": ("Metode", 92),
            "detail": ("Utledningssteg", 260),
        }
        for col, (title, width) in p_headers.items():
            self.proof_tree.heading(col, text=title)
            self.proof_tree.column(col, width=width, anchor=tk.CENTER if col in ("step", "fid") else tk.W)

        p_vsb = ttk.Scrollbar(self.tab_proof, orient=tk.VERTICAL, command=self.proof_tree.yview)
        self.proof_tree.configure(yscrollcommand=p_vsb.set)
        self.proof_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        p_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.proof_tree.bind("<Double-1>", self._on_proof_step_double_click)

        # --- FANE 3: Testrapport & Statistikk ---
        self.tab_log = tk.Frame(self.notebook, padx=10, pady=8)
        self.notebook.add(self.tab_log, text="  Testrapport & Statistikk  ")
        self.txt_log = ScrolledText(
            self.tab_log, height=10, font=("Consolas", 9), state=tk.DISABLED, relief=tk.FLAT, padx=8, pady=6
        )
        self.txt_log.pack(fill=tk.BOTH, expand=True)

        # 3) Statuslinje med fremdriftsindikator
        self.status_bar = tk.Frame(self, padx=12, pady=5)
        self.status_bar.pack(fill=tk.X)

        self.status_var = tk.StringVar(value="Klar. Velg fagområde og trykk «▶ Utled formler» (Ctrl+Enter).")
        self.lbl_status = tk.Label(self.status_bar, textvariable=self.status_var, font=("Segoe UI", 9))
        self.lbl_status.pack(side=tk.LEFT)

        self.progress = ttk.Progressbar(self.status_bar, mode="indeterminate", length=140)
        self.progress.pack(side=tk.RIGHT, padx=(8, 0))

    def _add_spin(
        self, parent: tk.Frame, label: str, var: tk.IntVar, frm: int, to: int, row: int, col: int
    ) -> None:
        lbl = tk.Label(parent, text=label, font=("Segoe UI", 8))
        lbl.grid(row=row, column=col, sticky=tk.W, padx=(0, 4), pady=2)
        self._spin_labels.append(lbl)
        ttk.Spinbox(parent, from_=frm, to=to, textvariable=var, width=6).grid(
            row=row, column=col + 1, sticky=tk.W, padx=(0, 12), pady=2
        )

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-Return>", lambda _e: self._start_derivation())
        self.bind("<Control-f>", lambda _e: self.entry_search.focus_set())
        self.bind("<Control-Shift-C>", lambda _e: self._copy_latex())

    # ------------------------------------------------------------------
    # Tema (Lys / Mørk modus)
    # ------------------------------------------------------------------

    def _toggle_theme(self) -> None:
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.theme = THEMES[self.theme_name]
        self.btn_theme.configure(text="☀ Lys" if self.theme_name == "dark" else "☾ Mørk")
        self._apply_theme()
        if self.current_latex_lines:
            self._render_current_math()

    def _apply_theme(self) -> None:
        t = self.theme
        self.configure(bg=t["bg"])

        # ttk-stiler
        self.style.configure("TFrame", background=t["bg"])
        self.style.configure("TPanedwindow", background=t["bg"])
        self.style.configure("TCheckbutton", background=t["surface"], foreground=t["fg"], font=("Segoe UI", 8))
        self.style.map("TCheckbutton", background=[("active", t["surface"])])
        self.style.configure(
            "TCombobox",
            fieldbackground=t["surface"],
            background=t["pill_bg"],
            foreground=t["fg"],
        )
        self.style.configure(
            "TSpinbox",
            fieldbackground=t["surface"],
            background=t["pill_bg"],
            foreground=t["fg"],
        )
        self.style.configure("TNotebook", background=t["bg"], borderwidth=0)
        self.style.configure(
            "TNotebook.Tab",
            background=t["pill_bg"],
            foreground=t["fg"],
            padding=(10, 5),
            font=("Segoe UI", 9),
        )
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", t["surface"])],
            foreground=[("selected", t["accent"])],
        )
        self.style.configure(
            "Treeview",
            background=t["surface"],
            fieldbackground=t["surface"],
            foreground=t["fg"],
            rowheight=28,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        self.style.configure(
            "Treeview.Heading",
            background=t["surface_alt"],
            foreground=t["muted"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
        )
        self.style.map(
            "Treeview",
            background=[("selected", t["select_bg"])],
            foreground=[("selected", t["select_fg"])],
        )

        # Treeview radfarger per metode
        self.tree.tag_configure("Aksiom", background=t["row_axiom"])
        self.tree.tag_configure("Integrasjon", background=t["row_int"])
        self.tree.tag_configure("Derivasjon", background=t["row_der"])
        self.tree.tag_configure("Substitusjon", background=t["row_sub"])

        # Rammer og tekst
        for frm in (
            self.header, self._title_box, self._ctrl_frame,
            self.left_panel, self.right_panel, self.quick_bar,
            self.filter_bar, self.method_pill_frame, self.tbl_frame,
            self.status_bar,
        ):
            frm.configure(bg=t["bg"])

        for card in (
            self.cfg_card, self.grid_cfg, self.chk_frame,
            self.tab_viewer, self.viewer_top, self.var_bar_wrap,
            self.var_pills_frame, self.action_bar, self.tab_proof, self.tab_log,
        ):
            card.configure(bg=t["surface"])

        self.cfg_card.configure(highlightbackground=t["border"], highlightcolor=t["border"])
        self.math_card.configure(bg=t["math_bg"], highlightbackground=t["border"], highlightcolor=t["border"])
        self.math_canvas.configure(bg=t["math_bg"])
        self.math_inner.configure(bg=t["math_bg"])
        self.lbl_math_display.configure(bg=t["math_bg"], fg=t["math_fg"])

        # Etiketter
        for lbl in (
            self.lbl_app_title, self.lbl_cat, self.lbl_preset,
            self.lbl_in_title, self.lbl_const, self.lbl_search, self.lbl_count,
            self.lbl_status,
        ):
            lbl.configure(bg=t["bg"], fg=t["fg"])
        self.lbl_app_sub.configure(bg=t["bg"], fg=t["muted"])
        self.lbl_in_hint.configure(bg=t["bg"], fg=t["muted"])

        for lbl in (
            self.lbl_cfg_title, self.lbl_origin, self.lbl_iso_hint,
            self.lbl_zoom, self.lbl_proof_hint, *self._spin_labels,
        ):
            lbl.configure(bg=t["surface"], fg=t["fg"])
        self.lbl_proof_hint.configure(fg=t["muted"])
        self.lbl_zoom.configure(fg=t["muted"])

        # Tekstfelt
        self.txt_formulas.configure(
            bg=t["surface"], fg=t["fg"], insertbackground=t["fg"],
            highlightthickness=1, highlightbackground=t["border"], highlightcolor=t["accent"],
        )
        self.entry_constants.configure(
            bg=t["surface"], fg=t["fg"], insertbackground=t["fg"],
            highlightthickness=1, highlightbackground=t["border"], highlightcolor=t["accent"],
        )
        self.entry_search.configure(
            bg=t["surface"], fg=t["fg"], insertbackground=t["fg"],
            highlightthickness=1, highlightbackground=t["border"], highlightcolor=t["accent"],
        )
        self.entry_latex_preview.configure(
            readonlybackground=t["surface_alt"], fg=t["muted"],
            highlightthickness=1, highlightbackground=t["border"],
        )
        self.txt_log.configure(
            bg=t["surface_alt"], fg=t["fg"],
            highlightthickness=1, highlightbackground=t["border"],
        )

        # Knapper
        self.btn_run.configure(
            bg=t["accent"], fg=t["accent_fg"],
            activebackground=t["accent_hover"], activeforeground=t["accent_fg"],
        )
        for btn in (
            self.btn_stop, self.btn_test, self.btn_export, self.btn_theme,
            self.btn_copy_uni, self.btn_copy_ascii, self.btn_save_png,
            self.btn_zoom_in, self.btn_zoom_out,
        ):
            btn.configure(
                bg=t["pill_bg"], fg=t["pill_fg"],
                activebackground=t["border"], activeforeground=t["fg"],
            )
        self.btn_copy_latex.configure(
            bg=t["accent"], fg=t["accent_fg"],
            activebackground=t["accent_hover"], activeforeground=t["accent_fg"],
        )
        for btn in self._quick_buttons:
            btn.configure(
                bg=t["surface"], fg=t["fg"],
                activebackground=t["pill_bg"], activeforeground=t["fg"],
                highlightthickness=1, highlightbackground=t["border"],
            )

        self._style_method_pills()
        self._style_var_pills()
        self._style_badge(self.current_record.method if self.current_record else None)

    def _style_method_pills(self) -> None:
        t = self.theme
        active = self.method_filter_var.get()
        for m, btn in self._method_buttons.items():
            if m == active:
                btn.configure(bg=t["pill_active_bg"], fg=t["pill_active_fg"])
            else:
                btn.configure(bg=t["pill_bg"], fg=t["pill_fg"])

    def _style_var_pills(self) -> None:
        t = self.theme
        for key, btn in self._var_pill_buttons.items():
            is_active = (key == self.active_isolated_var) or (key == "__reset__" and self.active_isolated_var is None)
            if is_active:
                btn.configure(bg=t["pill_active_bg"], fg=t["pill_active_fg"])
            else:
                btn.configure(bg=t["pill_bg"], fg=t["pill_fg"])

    def _style_badge(self, method: Optional[str]) -> None:
        t = self.theme
        mapping = {
            "Aksiom": (t["badge_axiom_bg"], t["badge_axiom_fg"]),
            "Integrasjon": (t["badge_int_bg"], t["badge_int_fg"]),
            "Derivasjon": (t["badge_der_bg"], t["badge_der_fg"]),
            "Substitusjon": (t["badge_sub_bg"], t["badge_sub_fg"]),
        }
        bg, fg = mapping.get(method or "", (t["pill_bg"], t["pill_fg"]))
        self.lbl_badge.configure(bg=bg, fg=fg)

    # ------------------------------------------------------------------
    # Inndata & Forhåndsvalg
    # ------------------------------------------------------------------

    def _insert_snippet(self, snippet: str) -> None:
        self.txt_formulas.insert(tk.INSERT, snippet)
        self.txt_formulas.focus_set()

    def _set_text(self, widget: ScrolledText, text: str) -> None:
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", text)
        widget.configure(state=tk.DISABLED)

    def _update_preset_choices(self) -> None:
        cat = self.category_var.get()
        names = [
            name for name, data in PRESETS.items()
            if cat == "Alle" or data.get("category") == cat
        ]
        self.preset_box.configure(values=names)
        if names:
            self.preset_var.set(names[0])
            self._load_preset(names[0])

    def _load_preset(self, name: str) -> None:
        if name not in PRESETS:
            return
        data = PRESETS[name]
        self.txt_formulas.delete("1.0", tk.END)
        self.txt_formulas.insert("1.0", str(data["formulas"]))
        self.entry_constants.delete(0, tk.END)
        self.entry_constants.insert(0, str(data["constants"]))
        cfg: EngineConfig = data["config"]  # type: ignore[assignment]
        self.var_depth.set(cfg.max_depth)
        self.var_ops.set(cfg.max_ops)
        self.var_vars.set(cfg.max_vars)
        self.var_max.set(cfg.max_formulas)
        self.status_var.set(f"Lastet inn: {name} — trykk «▶ Utled formler» (Ctrl+Enter).")

    def _set_running_state(self, running: bool) -> None:
        self.btn_run.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.btn_test.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.btn_stop.configure(state=tk.NORMAL if running else tk.DISABLED)
        if running:
            self.progress.start(12)
        else:
            self.progress.stop()

    def _stop_derivation(self) -> None:
        self.cancel_event.set()
        self.status_var.set("Stopper utledning...")

    # ------------------------------------------------------------------
    # Utledning & Selvtest
    # ------------------------------------------------------------------

    def _start_derivation(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            return
        formulas_text = self.txt_formulas.get("1.0", tk.END)
        constants_text = self.entry_constants.get()

        try:
            eqs, diffs, consts, sym_cache = parse_input_block(formulas_text, constants_text)
        except Exception as exc:
            messagebox.showerror("Syntaksfeil i inndata", str(exc))
            return

        if not eqs and not diffs:
            messagebox.showwarning("Tomt inndata", "Skriv inn minst én ligning eller differensialrelasjon.")
            return

        cfg = EngineConfig(
            max_depth=self.var_depth.get(),
            max_ops=self.var_ops.get(),
            max_vars=self.var_vars.get(),
            max_formulas=self.var_max.get(),
            use_differentiation=self.var_use_der.get(),
            use_integration=self.var_use_int.get(),
            use_substitution=self.var_use_sub.get(),
            use_parenthesis_factoring=self.var_paren.get(),
            assume_nonzero_symbols=self.var_nonzero.get(),
        )

        self.cancel_event.clear()
        self._set_running_state(True)
        self.status_var.set("Starter ren symbolsk utledning...")
        preset_name = self.preset_var.get()

        def worker() -> None:
            t0 = time.perf_counter()
            engine = SymbolicFormulaEngine(cfg)
            records = engine.run(
                eqs,
                diffs,
                consts,
                cancel_event=self.cancel_event,
                progress_cb=lambda msg: self.after(0, lambda m=msg: self.status_var.set(m)),
            )
            dt = time.perf_counter() - t0

            log_lines = [
                f"Ferdig på {dt:.2f} s – utledet {len(records)} unike symbolske formler.",
                f"Fordeling: Aksiom={engine.stats['Aksiom']}, Integrasjon={engine.stats['Integrasjon']}, "
                f"Derivasjon={engine.stats['Derivasjon']}, Substitusjon={engine.stats['Substitusjon']}",
                f"Streng symbolsk sjekk: {'OK (0 flyttall)' if all(is_purely_symbolic(r.canonical) for r in records) else 'FEIL'}",
            ]
            if preset_name in PRESETS:
                expected = PRESETS[preset_name]["expected"]
                outcomes = verify_expected_formulas(engine, expected, sym_cache)  # type: ignore[arg-type]
                hits = sum(1 for _, _, ok, _ in outcomes if ok)
                log_lines.append("")
                log_lines.append(f"Verifikasjon mot kjente lover i '{preset_name}' ({hits}/{len(outcomes)} funnet):")
                for label, eq_str, ok, rec in outcomes:
                    tag = "[OK]  " if ok else "[IKKE]"
                    extra = f" -> {rec.fid}: {rec.unicode_str or rec.display_str} ({rec.method}, dybde {rec.depth})" if rec else ""
                    log_lines.append(f"  {tag} {label}: {eq_str}{extra}")

            self.after(0, lambda: self._on_derivation_done(engine, records, "\n".join(log_lines)))

        self.worker_thread = threading.Thread(target=worker, daemon=True)
        self.worker_thread.start()

    def _on_derivation_done(
        self, engine: SymbolicFormulaEngine, records: List[FormulaRecord], log_text: str
    ) -> None:
        self.engine = engine
        self.records = records
        self._set_running_state(False)
        self._refresh_table()
        self._set_text(self.txt_log, log_text)
        stopped = " (stoppet av bruker)" if self.cancel_event.is_set() else ""
        self.status_var.set(f"Ferdig{stopped}: {len(records)} unike symbolske formler.")

        # Velg første utledede formel automatisk slik at brukeren umiddelbart ser rendret formel
        if self.filtered_records:
            pick = next((r for r in self.filtered_records if r.depth >= 1), self.filtered_records[0])
            self.tree.selection_set(pick.fid)
            self.tree.see(pick.fid)
            self.notebook.select(0)

    def _start_selftest(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            return
        cat = self.category_var.get()
        self._set_running_state(True)
        scope = "alle fagområder" if cat == "Alle" else cat
        self.status_var.set(f"Kjører full symbolsk selvtest ({scope})...")
        self.notebook.select(2)

        def worker() -> None:
            passed, report = run_physics_selftest(category=cat)
            self.after(0, lambda: self._on_selftest_done(passed, report, scope))

        self.worker_thread = threading.Thread(target=worker, daemon=True)
        self.worker_thread.start()

    def _on_selftest_done(self, passed: bool, report: str, scope: str) -> None:
        self._set_running_state(False)
        self._set_text(self.txt_log, report)
        self.notebook.select(2)
        self.status_var.set(
            f"Fysikk-test ({scope}): ALLE BESTÅTT!" if passed else f"Fysikk-test ({scope}): Se rapport."
        )

    # ------------------------------------------------------------------
    # Tabell, filtrering og sortering
    # ------------------------------------------------------------------

    def _set_method_filter(self, method: str) -> None:
        self.method_filter_var.set(method)
        self._style_method_pills()
        self._refresh_table()

    def _refresh_table(self) -> None:
        query = self.search_var.get().strip().lower()
        method_flt = self.method_filter_var.get()

        self.filtered_records = []
        for rec in self.records:
            if method_flt != "Alle" and rec.method != method_flt:
                continue
            haystack = f"{rec.unicode_str} {rec.display_str} {rec.note}".lower()
            if query and query not in haystack:
                continue
            self.filtered_records.append(rec)

        self.tree.delete(*self.tree.get_children())
        for rec in self.filtered_records:
            self.tree.insert(
                "",
                tk.END,
                iid=rec.fid,
                values=(rec.fid, rec.unicode_str or rec.display_str, rec.method, rec.depth, len(rec.symbols)),
                tags=(rec.method,),
            )
        self.lbl_count.configure(text=f"{len(self.filtered_records)} / {len(self.records)} formler")

    def _sort_tree(self, col: str) -> None:
        rev = self.sort_reverse.get(col, False)
        self.sort_reverse[col] = not rev

        key_funcs = {
            "fid": lambda r: int(r.fid[1:]),
            "formula": lambda r: r.unicode_str or r.display_str,
            "method": lambda r: r.method,
            "depth": lambda r: r.depth,
            "nvars": lambda r: len(r.symbols),
        }
        self.records.sort(key=key_funcs[col], reverse=rev)
        self._refresh_table()

    # ------------------------------------------------------------------
    # Moderne formelvisning, variabelisolasjon & klikkbart bevistre
    # ------------------------------------------------------------------

    def _get_selected_record(self) -> Optional[FormulaRecord]:
        sel = self.tree.selection()
        if not sel or not self.engine:
            return None
        return self.engine.by_id.get(sel[0])

    def _center_math_display(self, _event=None) -> None:
        self.math_canvas.update_idletasks()
        cw = self.math_canvas.winfo_width()
        ch = self.math_canvas.winfo_height()
        iw = self.math_inner.winfo_reqwidth()
        ih = self.math_inner.winfo_reqheight()
        x = max(cw // 2, iw // 2)
        y = max(ch // 2, ih // 2)
        self.math_canvas.coords(self.math_window_id, x, y)
        self.math_canvas.configure(scrollregion=(0, 0, max(cw, iw), max(ch, ih)))

    def _change_zoom(self, delta: int) -> None:
        self.zoom_pct = max(70, min(175, self.zoom_pct + delta))
        self.lbl_zoom.configure(text=f"{self.zoom_pct}%")
        if self.current_latex_lines:
            self._render_current_math()

    def _rebuild_var_pills(self, rec: FormulaRecord) -> None:
        for child in self.var_pills_frame.winfo_children():
            child.destroy()
        self._var_pill_buttons.clear()

        btn_reset = tk.Button(
            self.var_pills_frame,
            text="Standard",
            font=("Segoe UI", 8, "bold"),
            relief=tk.FLAT,
            padx=8,
            pady=2,
            cursor="hand2",
            command=lambda: self._select_isolated_var(None),
        )
        btn_reset.pack(side=tk.LEFT, padx=(0, 4))
        self._var_pill_buttons["__reset__"] = btn_reset

        for sym in sorted(rec.symbols, key=lambda s: s.name):
            lbl = symbol_to_unicode(sym.name)
            btn = tk.Button(
                self.var_pills_frame,
                text=lbl,
                font=("Segoe UI", 9, "bold"),
                relief=tk.FLAT,
                padx=8,
                pady=2,
                cursor="hand2",
                command=lambda name=sym.name: self._select_isolated_var(name),
            )
            btn.pack(side=tk.LEFT, padx=2)
            self._var_pill_buttons[sym.name] = btn

        self._style_var_pills()

    def _on_select_formula(self, _event=None) -> None:
        rec = self._get_selected_record()
        if not rec or not self.engine:
            return

        self.current_record = rec
        self.active_isolated_var = None

        self.lbl_badge.configure(text=f"{rec.fid} • {rec.method} (dybde {rec.depth})")
        self._style_badge(rec.method)
        self.lbl_origin.configure(text=rec.note)

        self._rebuild_var_pills(rec)
        self._display_equations([rec.display_eq])
        self._populate_proof_tree(rec)

    def _select_isolated_var(self, target_name: Optional[str]) -> None:
        rec = self.current_record
        if not rec:
            return

        self.active_isolated_var = target_name
        self._style_var_pills()

        if target_name is None:
            self.lbl_origin.configure(text=rec.note)
            self._display_equations([rec.display_eq])
            return

        target_sym = next((s for s in rec.symbols if s.name == target_name), None)
        if target_sym is None:
            return

        # Bruk forhåndskalkulert eksakt løsning hvis tilgjengelig, ellers sp.solve
        eqs_out: List[sp.Eq] = []
        if target_sym in rec.linear_sols:
            eqs_out.append(sp.Eq(target_sym, sp.factor_terms(sp.cancel(rec.linear_sols[target_sym]))))
        else:
            try:
                sols = sp.solve(rec.canonical, target_sym)
            except Exception:
                sols = []
            for sol in sols:
                if is_purely_symbolic(sol):
                    eqs_out.append(sp.Eq(target_sym, sp.simplify(sol)))

        uni_var = symbol_to_unicode(target_name)
        if eqs_out:
            self.lbl_origin.configure(
                text=f"Isolert symbolsk for {uni_var} fra {rec.fid} ({len(eqs_out)} løsning{'er' if len(eqs_out) > 1 else ''})"
            )
            self._display_equations(eqs_out)
        else:
            self.lbl_origin.configure(text=f"Fant ingen lukket symbolsk løsning for {uni_var} i {rec.fid}.")
            self._photo_ref = None
            self.lbl_math_display.configure(
                image="",
                text=f"Ingen lukket symbolsk isolasjon for {uni_var} i:\n{rec.unicode_str or rec.display_str}",
                font=("Segoe UI", 12),
            )
            self._center_math_display()

    def _display_equations(self, eqs: List[sp.Eq]) -> None:
        self.current_latex_lines = [expr_to_latex(eq) for eq in eqs]
        self.current_unicode_lines = [eq_to_unicode_str(eq) for eq in eqs]
        self.current_ascii_lines = [eq_to_readable_str(eq) for eq in eqs]
        self.latex_preview_var.set("   |   ".join(self.current_latex_lines))
        self._render_current_math()

    def _render_current_math(self) -> None:
        t = self.theme
        fontsize = max(12, int(22 * self.zoom_pct / 100))
        photo = self.renderer.render_photo_image(
            tk,
            self.current_latex_lines,
            fontsize=fontsize,
            fg_color=t["math_fg"],
            bg_color=t["math_bg"],
            dpi=145,
        )
        if photo is not None:
            self._photo_ref = photo
            self.lbl_math_display.configure(image=photo, text="")
        else:
            self._photo_ref = None
            fallback = "\n".join(self.current_unicode_lines)
            self.lbl_math_display.configure(
                image="",
                text=fallback,
                font=("Cambria Math", max(13, int(16 * self.zoom_pct / 100))),
            )
        self._center_math_display()

    def _populate_proof_tree(self, rec: FormulaRecord) -> None:
        if not self.engine:
            return
        self.proof_tree.delete(*self.proof_tree.get_children())
        chain = self.engine.build_proof_chain(rec.fid)
        for idx, step in enumerate(chain, start=1):
            p_str = f" [{', '.join(step.parents)}]" if step.parents else ""
            self.proof_tree.insert(
                "",
                tk.END,
                iid=f"step_{idx}_{step.fid}",
                values=(idx, step.fid, step.unicode_str or step.display_str, step.method, f"{step.note}{p_str}"),
            )

    def _on_proof_step_double_click(self, _event=None) -> None:
        sel = self.proof_tree.selection()
        if not sel:
            return
        vals = self.proof_tree.item(sel[0], "values")
        if len(vals) >= 2:
            fid = str(vals[1])
            if self.tree.exists(fid):
                self.tree.selection_set(fid)
                self.tree.see(fid)
                self.notebook.select(0)

    # ------------------------------------------------------------------
    # Kopiering & Eksport
    # ------------------------------------------------------------------

    def _copy_to_clipboard(self, text: str, label: str) -> None:
        if not text:
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status_var.set(f"Kopierte {label} til utklippstavlen.")

    def _copy_latex(self) -> None:
        self._copy_to_clipboard("\n".join(self.current_latex_lines), "LaTeX")

    def _copy_unicode(self) -> None:
        self._copy_to_clipboard("\n".join(self.current_unicode_lines), "Unicode-formel")

    def _copy_ascii(self) -> None:
        self._copy_to_clipboard("\n".join(self.current_ascii_lines), "inndata-syntaks")

    def _save_formula_png(self) -> None:
        if not self.current_latex_lines or not self.renderer.available:
            return
        default_name = f"{self.current_record.fid}.png" if self.current_record else "formel.png"
        path = filedialog.asksaveasfilename(
            title="Lagre formel som høyoppløselig PNG",
            initialfile=default_name,
            defaultextension=".png",
            filetypes=[("PNG-bilde", "*.png")],
        )
        if not path:
            return
        t = self.theme
        ok = self.renderer.save_png(
            path,
            self.current_latex_lines,
            fontsize=28,
            fg_color=t["math_fg"],
            bg_color=t["math_bg"],
            dpi=220,
        )
        if ok:
            self.status_var.set(f"Lagret høyoppløselig formelbilde til {path}")
        else:
            messagebox.showerror("Feil", "Kunne ikke lagre PNG-bilde.")

    def _export_results(self) -> None:
        if not self.records:
            messagebox.showinfo("Ingen formler", "Utled formler først før eksport.")
            return
        path = filedialog.asksaveasfilename(
            title="Eksporter formelsamling (HTML med MathJax eller Markdown/LaTeX)",
            defaultextension=".html",
            filetypes=[
                ("Moderne HTML (MathJax)", "*.html"),
                ("Markdown med LaTeX", "*.md"),
                ("Ren tekst (Unicode)", "*.txt"),
            ],
        )
        if not path:
            return

        lower = path.lower()
        if lower.endswith(".html"):
            title = self.preset_var.get() or "Symbolsk formelsamling"
            content = export_records_html(self.records, title=title)
        elif lower.endswith(".txt"):
            lines = [
                f"{rec.fid:4s} | {rec.unicode_str or rec.display_str:42s} | {rec.method:12s} | {rec.note}"
                for rec in self.records
            ]
            content = "\n".join(lines) + "\n"
        else:
            lines = [
                "# Utledede symbolske formler",
                "",
                "| ID | Formel (LaTeX) | Metode | Dybde | Opprinnelse |",
                "|---|---|---|---|---|",
            ]
            for rec in self.records:
                tex = rec.latex_str or expr_to_latex(rec.display_eq)
                lines.append(
                    f"| {rec.fid} | `${tex}$` | {rec.method} | {rec.depth} | {rec.note} |"
                )
            content = "\n".join(lines) + "\n"

        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        self.status_var.set(f"Eksporterte {len(self.records)} formler til {path}")
