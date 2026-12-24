"""Høyoppløselig LaTeX/Mathtext-rendring til PNG og Tkinter PhotoImage uten ekstern TeX-installasjon."""

from __future__ import annotations

import base64
import io
from collections import OrderedDict
from typing import Optional, Sequence, Tuple

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    HAS_MATPLOTLIB = True
except Exception:
    HAS_MATPLOTLIB = False


class MathImageRenderer:
    """Rendrer én eller flere LaTeX-ligninger til skarpe PNG-bilder i minnet med LRU-cache."""

    def __init__(self, max_cache: int = 160) -> None:
        self.available = HAS_MATPLOTLIB
        self._max_cache = max_cache
        self._png_cache: OrderedDict[Tuple[Tuple[str, ...], int, str, str, int], bytes] = OrderedDict()
        if self.available:
            plt.rcParams["mathtext.fontset"] = "stix"
            plt.rcParams["font.family"] = "STIXGeneral"

    def render_png_bytes(
        self,
        latex_lines: Sequence[str],
        fontsize: int = 20,
        fg_color: str = "#0F172A",
        bg_color: str = "#FFFFFF",
        dpi: int = 150,
    ) -> Optional[bytes]:
        """Returnerer PNG-bytes for én eller flere LaTeX-linjer, eller None ved feil."""
        if not self.available or not latex_lines:
            return None

        cleaned = tuple(line.strip() for line in latex_lines if line.strip())
        if not cleaned:
            return None

        cache_key = (cleaned, fontsize, fg_color, bg_color, dpi)
        cached = self._png_cache.get(cache_key)
        if cached is not None:
            self._png_cache.move_to_end(cache_key)
            return cached

        try:
            n = len(cleaned)
            fig_h = max(0.85, 0.72 * n)
            fig = Figure(figsize=(8.0, fig_h), dpi=dpi, facecolor=bg_color)
            canvas = FigureCanvasAgg(fig)

            if n == 1:
                fig.text(
                    0.5,
                    0.5,
                    f"${cleaned[0]}$",
                    ha="center",
                    va="center",
                    fontsize=fontsize,
                    color=fg_color,
                )
            else:
                # Plasser flere løsninger pent vertikalt over hverandre
                for idx, tex in enumerate(cleaned):
                    y = 1.0 - (idx + 0.5) / n
                    fig.text(
                        0.5,
                        y,
                        f"${tex}$",
                        ha="center",
                        va="center",
                        fontsize=max(14, fontsize - 2),
                        color=fg_color,
                    )

            buf = io.BytesIO()
            canvas.print_figure(
                buf,
                format="png",
                dpi=dpi,
                facecolor=bg_color,
                bbox_inches="tight",
                pad_inches=0.16,
            )
            png_bytes = buf.getvalue()
        except Exception:
            return None

        self._png_cache[cache_key] = png_bytes
        while len(self._png_cache) > self._max_cache:
            self._png_cache.popitem(last=False)
        return png_bytes

    def render_photo_image(
        self,
        tk_module,
        latex_lines: Sequence[str],
        fontsize: int = 20,
        fg_color: str = "#0F172A",
        bg_color: str = "#FFFFFF",
        dpi: int = 150,
    ):
        """Returnerer et tk.PhotoImage (PNG) klart for visning i Label/Canvas, eller None."""
        png_bytes = self.render_png_bytes(
            latex_lines,
            fontsize=fontsize,
            fg_color=fg_color,
            bg_color=bg_color,
            dpi=dpi,
        )
        if not png_bytes:
            return None
        try:
            b64 = base64.b64encode(png_bytes)
            return tk_module.PhotoImage(data=b64)
        except Exception:
            return None

    def save_png(
        self,
        path: str,
        latex_lines: Sequence[str],
        fontsize: int = 26,
        fg_color: str = "#0F172A",
        bg_color: str = "#FFFFFF",
        dpi: int = 220,
    ) -> bool:
        """Lagrer høyoppløselig PNG av valgt formel til fil."""
        png_bytes = self.render_png_bytes(
            latex_lines,
            fontsize=fontsize,
            fg_color=fg_color,
            bg_color=bg_color,
            dpi=dpi,
        )
        if not png_bytes:
            return False
        with open(path, "wb") as fh:
            fh.write(png_bytes)
        return True
