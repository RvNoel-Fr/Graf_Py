"""Moteur de rendu Matplotlib haute qualité et export PNG / JPG / SVG."""

from __future__ import annotations

import colorsys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

from matplotlib.axes import Axes
import matplotlib as mpl
import matplotlib.dates as mdates
from matplotlib.figure import Figure
from matplotlib.legend import Legend
from matplotlib.lines import Line2D
import matplotlib.patheffects as pe
import numpy as np
import pandas as pd
from PIL import Image

from analysis import TREND_TYPE_LABELS, TrendlineResult, format_trendline_legend
from csv_loader import (
    CsvDataset,
    compute_x_series,
    get_axis_base_color,
    get_unit_display_label,
    translate_x_label_en,
)


PlotThemeName = Literal["Clair Moderne", "Publication Scientifique", "Sombre Élégant"]
LineStyleMode = Literal["Lignes", "Points", "Lignes + Points"]

INTERVAL_PALETTE: tuple[str, ...] = (
    "#2563EB",  # Bleu (par défaut)
    "#10B981",  # Vert émeraude
    "#F59E0B",  # Ambre
    "#8B5CF6",  # Violet
    "#EC4899",  # Rose
    "#06B6D4",  # Cyan
    "#EF4444",  # Rouge
    "#84CC16",  # Vert lime
)


@dataclass
class SavedInterval:
    """Intervalle conservé sur le graphique avec sa propre couleur."""

    x_min: float
    x_max: float
    color: str = "#2563EB"
    label: str = ""


@dataclass
class CurveConfig:
    """Configuration visuelle d'une voie à tracer."""

    name: str
    color: str
    visible: bool = True
    line_width: float = 1.0
    unit: str = ""
    y_axis: str = "y1"
    display_name: str = ""

    @property
    def label(self) -> str:
        return self.display_name.strip() or self.name


@dataclass
class VerticalLineAnnotation:
    """Ligne verticale repère tracée sur le graphique."""

    x: float
    color: str = "#EF4444"
    linestyle: str = "--"
    linewidth: float = 1.6
    label: str = ""


@dataclass
class HorizontalLineAnnotation:
    """Ligne horizontale repère tracée sur un axe Y donné."""

    y: float
    axis_key: str = "y1"
    color: str = "#10B981"
    linestyle: str = "--"
    linewidth: float = 1.6
    label: str = ""


@dataclass
class TextAnnotation:
    """Zone de texte libre placée sur le graphique."""

    x: float
    y: float
    text: str
    axis_key: str = "y1"
    color: Optional[str] = None
    bg_color: Optional[str] = None
    font_size: float = 10.0
    show_box: bool = True


@dataclass
class ArrowAnnotation:
    """Flèche orientée (départ -> pointe) positionnable à la souris."""

    x1: float
    y1: float
    x2: float
    y2: float
    axis_key: str = "y1"
    color: str = "#F59E0B"
    linewidth: float = 2.0
    head_scale: float = 15.0
    label: str = ""


@dataclass
class PlotSettings:
    """Paramètres globaux du graphique."""

    x_column: Optional[str] = None  # None => Index (0, 1, 2, ...)
    x_in_hours: bool = False
    pdt_seconds: Optional[float] = None
    title: str = "Courbes des voies sélectionnées"
    show_title: bool = True
    x_label: str = ""
    y_label: str = "Valeurs"
    theme: PlotThemeName = "Clair Moderne"
    style_mode: LineStyleMode = "Lignes"
    line_width: float = 1.0
    marker_size: float = 4.5
    show_grid: bool = True
    show_legend: bool = True
    legend_loc: str = "best"
    legend_manual_xy: Optional[tuple[float, float]] = None
    legend_font_size: float = 9.0
    legend_font_color: Optional[str] = None
    axis_font_family: Optional[str] = None
    axis_label_size: Optional[float] = None
    axis_tick_size: Optional[float] = None
    curves: list[CurveConfig] = field(default_factory=list)
    trendlines: list[TrendlineResult] = field(default_factory=list)
    show_trendline_equations: bool = True
    selected_interval: Optional[tuple[float, float]] = None
    active_interval_color: Optional[str] = None
    saved_intervals: list[SavedInterval] = field(default_factory=list)
    vlines: list[VerticalLineAnnotation] = field(default_factory=list)
    hlines: list[HorizontalLineAnnotation] = field(default_factory=list)
    text_annotations: list[TextAnnotation] = field(default_factory=list)
    arrows: list[ArrowAnnotation] = field(default_factory=list)
    selected_annotation: Optional[tuple[str, int]] = None
    preview_arrow: Optional[ArrowAnnotation] = None
    selected_curve: Optional[str] = None


_THEMES: dict[PlotThemeName, dict[str, str]] = {
    "Clair Moderne": {
        "fig_bg": "#FFFFFF",
        "ax_bg": "#F8FAFC",
        "fg": "#0F172A",
        "muted": "#475569",
        "grid": "#CBD5E1",
        "spine": "#94A3B8",
        "legend_bg": "#FFFFFF",
        "legend_edge": "#CBD5E1",
    },
    "Publication Scientifique": {
        "fig_bg": "#FFFFFF",
        "ax_bg": "#FFFFFF",
        "fg": "#111827",
        "muted": "#374151",
        "grid": "#E5E7EB",
        "spine": "#1F2937",
        "legend_bg": "#FFFFFF",
        "legend_edge": "#D1D5DB",
    },
    "Sombre Élégant": {
        "fig_bg": "#0F172A",
        "ax_bg": "#1E293B",
        "fg": "#F1F5F9",
        "muted": "#CBD5E1",
        "grid": "#334155",
        "spine": "#475569",
        "legend_bg": "#0F172A",
        "legend_edge": "#475569",
    },
}


class PlotEngine:
    """Construit et exporte des graphiques Matplotlib prêts pour publication."""

    def __init__(self, figsize: tuple[float, float] = (9.5, 5.8), dpi: int = 110) -> None:
        self.figure = Figure(figsize=figsize, dpi=dpi)
        self.axes: Axes = self.figure.add_subplot(111)
        self.all_axes: list[Axes] = [self.axes]
        self.axis_map: dict[str, Axes] = {"y1": self.axes}
        self.legend_obj: Optional[Legend] = None
        self._interval_artists: list = []
        self._annotation_artists: list = []
        self._trendline_artists: list = []
        self._text_artist_pairs: list[tuple[TextAnnotation, object]] = []
        self._curve_artists: list[tuple[CurveConfig, Line2D, Axes, float]] = []
        self._curve_halo: Optional[Line2D] = None
        self._default_x_label: str = "Index d'échantillon"
        self._ordered_axis_keys: list[str] = []
        self._plotted_per_axis: dict[str, list[CurveConfig]] = {}
        self._data_auto_limits: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {}
        self._configure_svg_defaults()

    @staticmethod
    def _configure_svg_defaults() -> None:
        # Conserve les polices éditables et vectorielles dans les SVG
        mpl.rcParams["svg.fonttype"] = "none"
        mpl.rcParams["axes.unicode_minus"] = False

    @staticmethod
    def _axis_sort_key(axis_name: str) -> tuple[int, str]:
        if axis_name.startswith("y") and axis_name[1:].isdigit():
            return (int(axis_name[1:]), axis_name)
        return (999, axis_name)

    @staticmethod
    def _readable_axis_color(hex_color: str, dark_bg: bool) -> str:
        if not dark_bg:
            return hex_color
        h = hex_color.lstrip("#")
        r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
        hue, lightness, sat = colorsys.rgb_to_hls(r, g, b)
        lightness = max(lightness, 0.62)
        nr, ng, nb = colorsys.hls_to_rgb(hue, lightness, sat)
        return f"#{int(round(nr * 255)):02X}{int(round(ng * 255)):02X}{int(round(nb * 255)):02X}"

    def render(self, dataset: Optional[CsvDataset], settings: PlotSettings) -> None:
        """Met à jour la figure Matplotlib (mono ou multi-axes Y) à partir du dataset."""
        palette = _THEMES[settings.theme]
        self.figure.patch.set_facecolor(palette["fig_bg"])
        self._interval_artists.clear()
        self._annotation_artists.clear()
        self._trendline_artists.clear()
        self._text_artist_pairs.clear()
        self._curve_artists.clear()
        self._curve_halo = None
        self._ordered_axis_keys = []
        self._plotted_per_axis = {}
        self._data_auto_limits = {}
        self.legend_obj = None
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        self.axes = ax
        self.all_axes = [ax]
        self.axis_map = {"y1": ax}
        ax.set_facecolor(palette["ax_bg"])

        for spine_name in ("top", "right"):
            ax.spines[spine_name].set_visible(settings.theme == "Publication Scientifique")
            ax.spines[spine_name].set_color(palette["spine"])
        for spine_name in ("bottom", "left"):
            ax.spines[spine_name].set_color(palette["spine"])
            ax.spines[spine_name].set_linewidth(1.0)

        ax.tick_params(colors=palette["muted"], labelsize=9.5)

        if dataset is None:
            ax.text(
                0.5,
                0.5,
                "Chargez un fichier CSV pour visualiser vos voies",
                transform=ax.transAxes,
                ha="center",
                va="center",
                fontsize=12,
                color=palette["muted"],
            )
            ax.set_xticks([])
            ax.set_yticks([])
            self.figure.tight_layout(pad=0.8 if len(self._ordered_axis_keys) >= 3 else 1.4)
            return

        selected = [c for c in settings.curves if c.visible]
        if not selected:
            ax.text(
                0.5,
                0.5,
                "Cochez au moins une voie dans le tableau de gauche",
                transform=ax.transAxes,
                ha="center",
                va="center",
                fontsize=11.5,
                color=palette["muted"],
            )
            ax.set_title(settings.title or dataset.file_path.name, color=palette["fg"], fontsize=13, fontweight="bold", pad=12)
            ax.grid(settings.show_grid, color=palette["grid"], linestyle="--", linewidth=0.7, alpha=0.8)
            self.figure.tight_layout(pad=0.8 if len(self._ordered_axis_keys) >= 3 else 1.4)
            return

        df = dataset.dataframe
        x_vals, is_datetime_x, default_x_label, _ = compute_x_series(
            dataset,
            x_column=settings.x_column,
            x_in_hours=settings.x_in_hours,
            pdt_seconds=settings.pdt_seconds,
        )
        self._default_x_label = default_x_label

        linestyle = "-" if settings.style_mode in ("Lignes", "Lignes + Points") else "None"
        marker = "o" if settings.style_mode in ("Points", "Lignes + Points") else None

        # Regrouper les courbes valides par axe Y (y1, y2, y3, ...)
        curves_by_axis: dict[str, list[CurveConfig]] = {}
        for curve in selected:
            if curve.name not in df.columns:
                continue
            if not pd.api.types.is_numeric_dtype(df[curve.name]):
                continue
            axis_key = (curve.y_axis or "y1").strip() or "y1"
            curves_by_axis.setdefault(axis_key, []).append(curve)

        ordered_axis_keys = sorted(curves_by_axis.keys(), key=self._axis_sort_key)
        compact_multi_y = len(ordered_axis_keys) >= 3
        y_outward_step = 44 if compact_multi_y else 52
        axis_map: dict[str, Axes] = {}
        for idx, axis_key in enumerate(ordered_axis_keys):
            if idx == 0:
                target_ax = ax
            else:
                target_ax = ax.twinx()
                target_ax.patch.set_visible(False)
                target_ax.spines["top"].set_visible(False)
                target_ax.spines["left"].set_visible(False)
                target_ax.spines["bottom"].set_visible(False)
                target_ax.spines["right"].set_visible(True)
                if idx >= 2:
                    target_ax.spines["right"].set_position(("outward", y_outward_step * (idx - 1)))
                self.all_axes.append(target_ax)
            axis_map[axis_key] = target_ax

        if len(ordered_axis_keys) > 1:
            ax.spines["right"].set_visible(False)
        self.axis_map = axis_map or {"y1": ax}

        plotted_any = False
        plotted_per_axis: dict[str, list[CurveConfig]] = {k: [] for k in ordered_axis_keys}

        for axis_key in ordered_axis_keys:
            target_ax = axis_map[axis_key]
            for curve in curves_by_axis[axis_key]:
                y_series = df[curve.name]
                y_vals = y_series.to_numpy(dtype=float)
                if is_datetime_x:
                    mask = y_series.notna() & x_vals.notna()
                    x_plot = x_vals[mask]
                    y_plot = y_vals[mask]
                else:
                    mask = np.isfinite(x_vals) & np.isfinite(y_vals)
                    x_plot = x_vals[mask]
                    y_plot = y_vals[mask]

                if len(y_plot) == 0:
                    continue

                lw = curve.line_width if curve.line_width > 0 else settings.line_width
                ms = settings.marker_size if marker else 0
                actual_lw = lw if linestyle != "None" else 0.0
                line = target_ax.plot(
                    x_plot,
                    y_plot,
                    label=curve.label,
                    color=curve.color,
                    linewidth=actual_lw,
                    linestyle=linestyle,
                    marker=marker,
                    markersize=ms,
                    antialiased=True,
                    zorder=2.0,
                )[0]
                line.set_pickradius(8.0)
                self._curve_artists.append((curve, line, target_ax, actual_lw))
                plotted_any = True
                plotted_per_axis[axis_key].append(curve)

        # Mise en forme des libellés et couleurs pour chaque axe Y actif
        is_dark = settings.theme == "Sombre Élégant"
        is_pub = settings.theme == "Publication Scientifique"
        axis_lang = "en" if is_pub else "fr"
        pub_grey = "#374151"
        for idx, axis_key in enumerate(ordered_axis_keys):
            target_ax = axis_map[axis_key]
            axis_curves = plotted_per_axis.get(axis_key, [])
            units = list(dict.fromkeys(c.unit.strip() for c in axis_curves if c.unit.strip()))
            unique_colors = list(dict.fromkeys(c.color for c in axis_curves))

            if is_pub:
                axis_color = pub_grey
            else:
                base_axis_hex = unique_colors[0] if len(unique_colors) == 1 else get_axis_base_color(axis_key)
                axis_color = self._readable_axis_color(base_axis_hex, is_dark)
            spine_side = "left" if idx == 0 else "right"
            target_ax.spines[spine_side].set_color(axis_color)
            target_ax.spines[spine_side].set_linewidth(1.15 if compact_multi_y else 1.3)
            y_tick_size = settings.axis_tick_size if settings.axis_tick_size is not None else (8.5 if compact_multi_y else 9.5)
            y_tick_pad = 2.0 if compact_multi_y else 3.5
            y_tick_len = 3.0 if compact_multi_y else 3.5
            target_ax.tick_params(
                axis="y",
                colors=axis_color,
                labelsize=y_tick_size,
                pad=y_tick_pad,
                length=y_tick_len,
            )

            if units:
                unit_labels = [get_unit_display_label(u, lang=axis_lang) for u in units]
                unit_str = ", ".join(unit_labels)
                if len(ordered_axis_keys) == 1 and settings.y_label.strip() and settings.y_label.strip() != "Valeurs":
                    y_lbl = f"{settings.y_label.strip()} ({', '.join(units)})"
                else:
                    y_lbl = unit_str
            else:
                if len(ordered_axis_keys) == 1:
                    raw_y = settings.y_label.strip()
                    y_lbl = ("Values" if (is_pub and (not raw_y or raw_y == "Valeurs")) else (raw_y or "Valeurs"))
                else:
                    y_lbl = axis_key

            y_lbl_size = settings.axis_label_size if settings.axis_label_size is not None else (9.2 if compact_multi_y else 10.5)
            y_lbl_pad = 3.0 if compact_multi_y else 8.0
            font_fam = settings.axis_font_family or mpl.rcParams["font.family"]
            target_ax.set_ylabel(
                y_lbl,
                color=axis_color,
                fontsize=y_lbl_size,
                labelpad=y_lbl_pad,
                fontfamily=font_fam,
            )
            for tick_lbl in target_ax.get_yticklabels():
                tick_lbl.set_fontfamily(font_fam)

        # Mémorise les limites automatiques exactes des courbes de données (avant tendances/annotations)
        if plotted_any:
            self._data_auto_limits = {
                ax_key: (
                    tuple(float(v) for v in ax.get_xlim()),
                    tuple(float(v) for v in ax_obj.get_ylim()),
                )
                for ax_key, ax_obj in self.axis_map.items()
            }  # type: ignore[assignment]

        # Superposition des courbes de tendance sur leurs axes Y respectifs
        if plotted_any and settings.trendlines:
            self._apply_trendlines(settings, palette, preserve_limits=True)

        if not plotted_any:
            ax.text(
                0.5,
                0.5,
                "Aucune donnée numérique exploitable pour les voies cochées",
                transform=ax.transAxes,
                ha="center",
                va="center",
                fontsize=11,
                color=palette["muted"],
            )
            ax.set_ylabel(settings.y_label.strip() or "Valeurs", color=palette["fg"], fontsize=10.5, labelpad=8)

        if is_datetime_x and plotted_any:
            locator = mdates.AutoDateLocator()
            formatter = mdates.ConciseDateFormatter(locator)
            ax.xaxis.set_major_locator(locator)
            ax.xaxis.set_major_formatter(formatter)

        title_pad = self._apply_legend(settings, palette, len(ordered_axis_keys)) if plotted_any else 12

        ax.set_title(
            (settings.title.strip() or dataset.file_path.stem) if settings.show_title else "",
            color=palette["fg"],
            fontsize=13,
            fontweight="bold",
            pad=title_pad,
        )
        x_lbl_default = translate_x_label_en(default_x_label) if is_pub else default_x_label
        x_lbl_final = settings.x_label.strip() or x_lbl_default
        x_font_fam = settings.axis_font_family or mpl.rcParams["font.family"]
        x_lbl_size = settings.axis_label_size if settings.axis_label_size is not None else 10.5
        x_tick_size = settings.axis_tick_size if settings.axis_tick_size is not None else 9.5
        ax.tick_params(axis="x", colors=palette["muted"], labelsize=x_tick_size)
        for tick_lbl in ax.get_xticklabels():
            tick_lbl.set_fontfamily(x_font_fam)
        ax.set_xlabel(
            x_lbl_final,
            color=pub_grey if is_pub else palette["fg"],
            fontsize=x_lbl_size,
            labelpad=8,
            fontfamily=x_font_fam,
        )

        if settings.show_grid:
            ax.grid(True, which="major", color=palette["grid"], linestyle="--", linewidth=0.75, alpha=0.85)
            ax.minorticks_on()
            ax.grid(True, which="minor", color=palette["grid"], linestyle=":", linewidth=0.45, alpha=0.45)

        if (settings.selected_interval is not None or settings.saved_intervals) and plotted_any:
            self.set_interval_highlight(
                settings.selected_interval,
                settings.theme,
                saved_intervals=settings.saved_intervals,
                active_color=settings.active_interval_color,
            )

        if plotted_any:
            self._ordered_axis_keys = ordered_axis_keys
            self._plotted_per_axis = plotted_per_axis
            self._apply_annotations(settings, palette)
            self.update_curve_highlight(settings.selected_curve, settings.theme)

        self.figure.tight_layout(pad=0.8 if compact_multi_y else 1.4)

    def update_presentation(self, dataset: Optional[CsvDataset], settings: PlotSettings) -> bool:
        """Met à jour la présentation (titre, axes, style, tracé, grille, thème) sans réinitialiser les zooms."""
        if dataset is None or not self._curve_artists or not self.all_axes:
            return False

        palette = _THEMES[settings.theme]
        is_dark = settings.theme == "Sombre Élégant"
        ax = self.axes

        self.figure.patch.set_facecolor(palette["fig_bg"])
        ax.set_facecolor(palette["ax_bg"])

        ax.spines["top"].set_visible(settings.theme == "Publication Scientifique")
        ax.spines["top"].set_color(palette["spine"])
        ax.spines["bottom"].set_color(palette["spine"])
        if len(self._ordered_axis_keys) <= 1:
            ax.spines["right"].set_visible(settings.theme == "Publication Scientifique")
            ax.spines["right"].set_color(palette["spine"])

        x_font_fam = settings.axis_font_family or mpl.rcParams["font.family"]
        x_tick_size = settings.axis_tick_size if settings.axis_tick_size is not None else 9.5
        ax.tick_params(axis="x", colors=palette["muted"], labelsize=x_tick_size)
        for tick_lbl in ax.get_xticklabels():
            tick_lbl.set_fontfamily(x_font_fam)

        linestyle = "-" if settings.style_mode in ("Lignes", "Lignes + Points") else "None"
        marker = "o" if settings.style_mode in ("Points", "Lignes + Points") else "None"
        ms = settings.marker_size if marker != "None" else 0.0
        cfg_by_name = {c.name: c for c in settings.curves}
        updated_artists: list[tuple[CurveConfig, Line2D, Axes, float]] = []
        for curve, line, target_ax, _ in self._curve_artists:
            fresh_cfg = cfg_by_name.get(curve.name, curve)
            actual_lw = settings.line_width if linestyle != "None" else 0.0
            line.set_linestyle(linestyle)
            line.set_marker(marker)
            line.set_markersize(ms)
            line.set_linewidth(actual_lw)
            line.set_label(fresh_cfg.label)
            updated_artists.append((fresh_cfg, line, target_ax, actual_lw))
        self._curve_artists = updated_artists

        is_pub = settings.theme == "Publication Scientifique"
        axis_lang = "en" if is_pub else "fr"
        pub_grey = "#374151"
        compact_multi_y = len(self._ordered_axis_keys) >= 3
        for idx, axis_key in enumerate(self._ordered_axis_keys):
            target_ax = self.axis_map.get(axis_key, ax)
            axis_curves = self._plotted_per_axis.get(axis_key, [])
            units = list(dict.fromkeys(c.unit.strip() for c in axis_curves if c.unit.strip()))
            unique_colors = list(dict.fromkeys(c.color for c in axis_curves))

            if is_pub:
                axis_color = pub_grey
            else:
                base_axis_hex = unique_colors[0] if len(unique_colors) == 1 else get_axis_base_color(axis_key)
                axis_color = self._readable_axis_color(base_axis_hex, is_dark)
            spine_side = "left" if idx == 0 else "right"
            target_ax.spines[spine_side].set_color(axis_color)
            y_tick_size = settings.axis_tick_size if settings.axis_tick_size is not None else (8.5 if compact_multi_y else 9.5)
            target_ax.tick_params(
                axis="y",
                colors=axis_color,
                labelsize=y_tick_size,
                pad=2.0 if compact_multi_y else 3.5,
                length=3.0 if compact_multi_y else 3.5,
            )

            if units:
                unit_labels = [get_unit_display_label(u, lang=axis_lang) for u in units]
                unit_str = ", ".join(unit_labels)
                if len(self._ordered_axis_keys) == 1 and settings.y_label.strip() and settings.y_label.strip() != "Valeurs":
                    y_lbl = f"{settings.y_label.strip()} ({', '.join(units)})"
                else:
                    y_lbl = unit_str
            else:
                if len(self._ordered_axis_keys) == 1:
                    raw_y = settings.y_label.strip()
                    y_lbl = ("Values" if (is_pub and (not raw_y or raw_y == "Valeurs")) else (raw_y or "Valeurs"))
                else:
                    y_lbl = axis_key
            y_lbl_size = settings.axis_label_size if settings.axis_label_size is not None else (9.2 if compact_multi_y else 10.5)
            target_ax.set_ylabel(
                y_lbl,
                color=axis_color,
                fontsize=y_lbl_size,
                labelpad=3.0 if compact_multi_y else 8.0,
                fontfamily=x_font_fam,
            )
            for tick_lbl in target_ax.get_yticklabels():
                tick_lbl.set_fontfamily(x_font_fam)

        if settings.show_grid:
            ax.grid(True, which="major", color=palette["grid"], linestyle="--", linewidth=0.75, alpha=0.85)
            ax.minorticks_on()
            ax.grid(True, which="minor", color=palette["grid"], linestyle=":", linewidth=0.45, alpha=0.45)
        else:
            ax.grid(False, which="both")

        title_pad = self._apply_legend(settings, palette, max(1, len(self._ordered_axis_keys)))
        ax.set_title(
            (settings.title.strip() or dataset.file_path.stem) if settings.show_title else "",
            color=palette["fg"],
            fontsize=13,
            fontweight="bold",
            pad=title_pad,
        )
        x_lbl_default = translate_x_label_en(self._default_x_label) if is_pub else self._default_x_label
        x_lbl_size = settings.axis_label_size if settings.axis_label_size is not None else 10.5
        ax.set_xlabel(
            settings.x_label.strip() or x_lbl_default,
            color=pub_grey if is_pub else palette["fg"],
            fontsize=x_lbl_size,
            labelpad=8,
            fontfamily=x_font_fam,
        )

        if settings.selected_interval is not None or settings.saved_intervals:
            self.set_interval_highlight(
                settings.selected_interval,
                settings.theme,
                saved_intervals=settings.saved_intervals,
                active_color=settings.active_interval_color,
            )
        self._apply_trendlines(settings, palette, preserve_limits=True)
        self._apply_annotations(settings, palette)
        self.update_curve_highlight(settings.selected_curve, settings.theme)
        title_pad = self._apply_legend(settings, palette, max(1, len(self._ordered_axis_keys)))
        ax.set_title(
            (settings.title.strip() or dataset.file_path.stem) if settings.show_title else "",
            color=palette["fg"],
            fontsize=13,
            fontweight="bold",
            pad=title_pad,
        )
        self.figure.tight_layout(pad=0.8 if compact_multi_y else 1.4)
        return True

    def _apply_legend(self, settings: PlotSettings, palette: dict[str, str], axis_count: int) -> float:
        """Construit ou met à jour la légende sans altérer les axes ni les limites."""
        if self.legend_obj is not None:
            try:
                self.legend_obj.remove()
            except ValueError:
                pass
            self.legend_obj = None

        if not settings.show_legend:
            return 12.0

        all_handles: list = []
        all_labels: list[str] = []
        for axis_obj in self.all_axes:
            h, lbl = axis_obj.get_legend_handles_labels()
            all_handles.extend(h)
            all_labels.extend(lbl)

        if not all_handles:
            return 12.0

        title_pad = 12.0
        ncol = 3 if len(all_handles) > 16 else (2 if len(all_handles) > 7 else 1)
        if settings.legend_loc in ("outside top", "outside bottom"):
            ncol = min(4, max(ncol, min(len(all_handles), 3)))

        top_ax = self.all_axes[-1]
        legend_kwargs: dict = {
            "ncol": ncol,
            "frameon": True,
            "facecolor": palette["legend_bg"],
            "edgecolor": palette["legend_edge"],
            "framealpha": 0.92,
            "fontsize": settings.legend_font_size,
        }
        if settings.legend_loc == "outside top":
            legend_kwargs["loc"] = "lower center"
            legend_kwargs["bbox_to_anchor"] = (0.5, 1.02)
            rows = (len(all_handles) + ncol - 1) // ncol
            title_pad = 22.0 + 16.0 * rows
        elif settings.legend_loc == "outside bottom":
            legend_kwargs["loc"] = "upper center"
            legend_kwargs["bbox_to_anchor"] = (0.5, -0.14)
        elif settings.legend_loc == "outside right":
            extra_right = 0.11 * max(0, axis_count - 1)
            legend_kwargs["loc"] = "center left"
            legend_kwargs["bbox_to_anchor"] = (1.03 + extra_right, 0.5)
            legend_kwargs["ncol"] = 1 if len(all_handles) <= 15 else 2
        elif settings.legend_loc == "manual" and settings.legend_manual_xy is not None:
            legend_kwargs["loc"] = settings.legend_manual_xy
        else:
            legend_kwargs["loc"] = settings.legend_loc or "best"

        leg = top_ax.legend(all_handles, all_labels, **legend_kwargs)
        text_color = settings.legend_font_color or palette["fg"]
        for txt in leg.get_texts():
            txt.set_color(text_color)
        leg.set_draggable(True)
        self.legend_obj = leg
        return title_pad

    def update_legend(self, settings: PlotSettings) -> None:
        """Met à jour uniquement la légende en conservant les axes, courbes et zooms."""
        if not self.all_axes:
            return
        palette = _THEMES[settings.theme]
        title_pad = self._apply_legend(settings, palette, len(self.all_axes))
        current_title = self.axes.get_title()
        if current_title:
            self.axes.set_title(
                current_title,
                color=palette["fg"],
                fontsize=13,
                fontweight="bold",
                pad=title_pad,
            )
        self.figure.tight_layout(pad=0.8 if len(self._ordered_axis_keys) >= 3 else 1.4)

    @staticmethod
    def _trendline_style(trend_type: str) -> str:
        return {
            "linear": "--",
            "polynomial": "-.",
            "exponential": ":",
            "moving_average": (0, (5, 2, 1, 2)),
            "time_constant": (0, (6, 2)),
        }.get(trend_type, "--")  # type: ignore[return-value]

    def _apply_trendlines(
        self,
        settings: PlotSettings,
        palette: dict[str, str],
        *,
        preserve_limits: bool = True,
    ) -> None:
        """Dessine les courbes de tendance sur leurs axes Y et l'encadré Équation/R²."""
        for artist in self._trendline_artists:
            try:
                artist.remove()
            except ValueError:
                pass
        self._trendline_artists.clear()

        if not self.all_axes or not settings.trendlines:
            return

        saved_xlim = self.axes.get_xlim() if preserve_limits else None
        saved_ylims = (
            {k: ax_obj.get_ylim() for k, ax_obj in self.axis_map.items()}
            if preserve_limits
            else {}
        )

        is_dark = settings.theme == "Sombre Élégant"
        eq_lines: list[str] = []

        for trend in settings.trendlines:
            target_ax = self.axis_map.get(trend.y_axis, self.axes)
            base_color = trend.color or ("#F8FAFC" if is_dark else "#111827")
            line_color = self._readable_axis_color(base_color, is_dark)
            ls = self._trendline_style(trend.trend_type)
            legend_lbl = format_trendline_legend(trend)

            line = target_ax.plot(
                trend.x_values,
                trend.y_values,
                label=legend_lbl,
                color=line_color,
                linestyle=ls,
                linewidth=2.3,
                alpha=0.98,
                antialiased=True,
                zorder=5.2,
                path_effects=[
                    pe.Stroke(linewidth=4.4, foreground=palette["ax_bg"], alpha=0.88),
                    pe.Normal(),
                ],
            )[0]
            self._trendline_artists.append(line)

            if trend.trend_type == "time_constant" and trend.tau_point is not None:
                tx_pt, ty_pt = trend.tau_point
                marker_pt = target_ax.plot(
                    [tx_pt],
                    [ty_pt],
                    marker="D",
                    markersize=6.5,
                    color=line_color,
                    markeredgecolor=palette["ax_bg"],
                    markeredgewidth=1.4,
                    zorder=5.6,
                )[0]
                self._trendline_artists.append(marker_pt)
                tau_ann = target_ax.annotate(
                    "τ (63%)",
                    xy=(tx_pt, ty_pt),
                    xytext=(6, 6),
                    textcoords="offset points",
                    fontsize=8.2,
                    fontweight="bold",
                    color=line_color,
                    zorder=5.7,
                    bbox={
                        "boxstyle": "round,pad=0.2",
                        "facecolor": palette["legend_bg"],
                        "edgecolor": line_color,
                        "linewidth": 0.8,
                        "alpha": 0.90,
                    },
                )
                self._trendline_artists.append(tau_ann)

            type_lbl = TREND_TYPE_LABELS.get(trend.trend_type, trend.trend_type)
            if trend.trend_type == "polynomial":
                type_lbl = f"Poly. deg.{trend.degree}"
            elif trend.trend_type == "moving_average":
                type_lbl = f"Moy. mobile (n={trend.window})"
            r2_str = f"  |  R² = {trend.r_squared:.4f}" if trend.r_squared is not None else ""
            scope_str = (
                " [zoom]"
                if trend.scope == "visible"
                else (" [interv.]" if trend.scope == "interval" or trend.use_interval else "")
            )
            eq_lines.append(f"• {trend.channel_name} ({type_lbl}{scope_str}) : {trend.equation_label}{r2_str}")

        if settings.show_trendline_equations and eq_lines:
            top_ax = self.all_axes[-1]
            # Évite de chevaucher la légende si celle-ci est en haut à gauche
            box_y = 0.03 if settings.legend_loc == "upper left" else 0.97
            va = "bottom" if settings.legend_loc == "upper left" else "top"
            txt = top_ax.text(
                0.015,
                box_y,
                "\n".join(eq_lines),
                transform=top_ax.transAxes,
                ha="left",
                va=va,
                fontsize=8.5,
                color=palette["fg"],
                zorder=6.2,
                bbox={
                    "boxstyle": "round,pad=0.4",
                    "facecolor": palette["legend_bg"],
                    "edgecolor": palette["legend_edge"],
                    "alpha": 0.90,
                },
            )
            self._trendline_artists.append(txt)

        if preserve_limits:
            if saved_xlim is not None:
                self.axes.set_xlim(saved_xlim)
            for k, lim in saved_ylims.items():
                if k in self.axis_map:
                    self.axis_map[k].set_ylim(lim)

    def reset_view_to_data(self) -> bool:
        """Réinitialise X et tous les axes Y (y1, y2, ...) sur les bornes complètes des données."""
        if not self.all_axes or not self._data_auto_limits:
            return False
        first_key = next(iter(self._data_auto_limits), None)
        if first_key is not None:
            self.axes.set_xlim(self._data_auto_limits[first_key][0])
        for ax_key, ax_obj in self.axis_map.items():
            if ax_key in self._data_auto_limits:
                ax_obj.set_ylim(self._data_auto_limits[ax_key][1])
        return True

    def update_trendlines(self, settings: PlotSettings) -> None:
        """Met à jour les courbes de tendance et la légende sans réinitialiser les zooms."""
        if not self.all_axes:
            return
        palette = _THEMES[settings.theme]
        self._apply_trendlines(settings, palette, preserve_limits=True)
        title_pad = self._apply_legend(settings, palette, max(1, len(self._ordered_axis_keys)))
        current_title = self.axes.get_title()
        if current_title:
            self.axes.set_title(
                current_title,
                color=palette["fg"],
                fontsize=13,
                fontweight="bold",
                pad=title_pad,
            )
        self.figure.tight_layout(pad=0.8 if len(self._ordered_axis_keys) >= 3 else 1.4)

    def _apply_annotations(self, settings: PlotSettings, palette: dict[str, str]) -> None:
        """Dessine lignes verticales, horizontales et zones de texte sans altérer le zoom."""
        for artist in self._annotation_artists:
            try:
                artist.remove()
            except ValueError:
                pass
        self._annotation_artists.clear()
        self._text_artist_pairs.clear()

        if not self.all_axes:
            return

        top_ax = self.all_axes[-1]
        sel = settings.selected_annotation
        sel_accent = "#38BDF8" if settings.theme == "Sombre Élégant" else "#2563EB"

        for idx, v in enumerate(settings.vlines):
            is_sel = sel == ("vline", idx)
            if is_sel:
                halo = self.axes.axvline(v.x, color=sel_accent, linestyle="-", linewidth=v.linewidth + 5.0, alpha=0.25, zorder=4)
                self._annotation_artists.append(halo)
                handle = top_ax.plot(
                    [v.x],
                    [0.5],
                    transform=top_ax.get_xaxis_transform(),
                    marker="D",
                    markersize=7,
                    color=sel_accent,
                    markeredgecolor="#FFFFFF",
                    markeredgewidth=1.0,
                    zorder=7,
                )[0]
                self._annotation_artists.append(handle)
            line = self.axes.axvline(
                v.x,
                color=v.color,
                linestyle=v.linestyle,
                linewidth=v.linewidth + (0.6 if is_sel else 0.0),
                zorder=5,
            )
            self._annotation_artists.append(line)
            if v.label.strip():
                lbl = top_ax.annotate(
                    v.label.strip(),
                    xy=(v.x, 0.98),
                    xycoords=("data", "axes fraction"),
                    ha="center",
                    va="top",
                    fontsize=8.8,
                    color=v.color,
                    bbox=dict(
                        boxstyle="round,pad=0.22",
                        facecolor=palette["legend_bg"],
                        edgecolor=sel_accent if is_sel else v.color,
                        linewidth=1.5 if is_sel else 1.0,
                        alpha=0.92,
                    ),
                    zorder=6,
                )
                self._annotation_artists.append(lbl)

        for idx, h in enumerate(settings.hlines):
            is_sel = sel == ("hline", idx)
            target_ax = self.axis_map.get(h.axis_key, self.axes)
            if is_sel:
                halo = target_ax.axhline(h.y, color=sel_accent, linestyle="-", linewidth=h.linewidth + 5.0, alpha=0.25, zorder=4)
                self._annotation_artists.append(halo)
                handle = target_ax.plot(
                    [0.5],
                    [h.y],
                    transform=target_ax.get_yaxis_transform(),
                    marker="D",
                    markersize=7,
                    color=sel_accent,
                    markeredgecolor="#FFFFFF",
                    markeredgewidth=1.0,
                    zorder=7,
                )[0]
                self._annotation_artists.append(handle)
            line = target_ax.axhline(
                h.y,
                color=h.color,
                linestyle=h.linestyle,
                linewidth=h.linewidth + (0.6 if is_sel else 0.0),
                zorder=5,
            )
            self._annotation_artists.append(line)
            if h.label.strip():
                lbl = target_ax.annotate(
                    h.label.strip(),
                    xy=(0.02, h.y),
                    xycoords=("axes fraction", "data"),
                    ha="left",
                    va="bottom",
                    fontsize=8.8,
                    color=h.color,
                    bbox=dict(
                        boxstyle="round,pad=0.22",
                        facecolor=palette["legend_bg"],
                        edgecolor=sel_accent if is_sel else h.color,
                        linewidth=1.5 if is_sel else 1.0,
                        alpha=0.92,
                    ),
                    zorder=6,
                )
                self._annotation_artists.append(lbl)

        for idx, t in enumerate(settings.text_annotations):
            is_sel = sel == ("text", idx)
            target_ax = self.axis_map.get(t.axis_key, self.axes)
            fg = t.color or palette["fg"]
            bg = t.bg_color or palette["legend_bg"]
            if t.show_box:
                bbox_cfg: Optional[dict] = dict(
                    boxstyle="round,pad=0.35",
                    facecolor=bg,
                    edgecolor=sel_accent if is_sel else fg,
                    linewidth=1.9 if is_sel else 0.9,
                    linestyle="--" if is_sel else "-",
                    alpha=0.94,
                )
            elif is_sel:
                bbox_cfg = dict(
                    boxstyle="round,pad=0.25",
                    facecolor="none",
                    edgecolor=sel_accent,
                    linewidth=1.5,
                    linestyle="--",
                )
            else:
                bbox_cfg = None
            ann = target_ax.annotate(
                t.text,
                xy=(t.x, t.y),
                xycoords="data",
                xytext=(0, 0),
                textcoords="offset points",
                fontsize=t.font_size,
                color=fg,
                bbox=bbox_cfg,
                zorder=6,
            )
            self._annotation_artists.append(ann)
            self._text_artist_pairs.append((t, ann))

        for idx, a in enumerate(settings.arrows):
            is_sel = sel == ("arrow", idx)
            target_ax = self.axis_map.get(a.axis_key, self.axes)
            if is_sel:
                halo = target_ax.annotate(
                    "",
                    xy=(a.x2, a.y2),
                    xytext=(a.x1, a.y1),
                    xycoords="data",
                    textcoords="data",
                    arrowprops=dict(
                        arrowstyle="-|>",
                        color=sel_accent,
                        lw=a.linewidth + 4.0,
                        mutation_scale=a.head_scale + 3.0,
                        alpha=0.28,
                    ),
                    zorder=5,
                )
                self._annotation_artists.append(halo)
            arr = target_ax.annotate(
                a.label.strip() if a.label.strip() else "",
                xy=(a.x2, a.y2),
                xytext=(a.x1, a.y1),
                xycoords="data",
                textcoords="data",
                ha="center",
                va="center",
                fontsize=9.0,
                color=a.color,
                arrowprops=dict(
                    arrowstyle="-|>",
                    color=a.color,
                    lw=a.linewidth,
                    mutation_scale=a.head_scale,
                    shrinkA=0,
                    shrinkB=0,
                ),
                zorder=6,
            )
            self._annotation_artists.append(arr)
            if is_sel:
                handles = target_ax.plot(
                    [a.x1, a.x2],
                    [a.y1, a.y2],
                    linestyle="None",
                    marker="o",
                    markersize=7.5,
                    color=sel_accent,
                    markeredgecolor="#FFFFFF",
                    markeredgewidth=1.2,
                    zorder=7,
                )[0]
                self._annotation_artists.append(handles)

        if settings.preview_arrow is not None:
            pa = settings.preview_arrow
            target_ax = self.axis_map.get(pa.axis_key, self.axes)
            prev = target_ax.annotate(
                "",
                xy=(pa.x2, pa.y2),
                xytext=(pa.x1, pa.y1),
                xycoords="data",
                textcoords="data",
                arrowprops=dict(
                    arrowstyle="-|>",
                    color=pa.color,
                    lw=pa.linewidth,
                    ls="--",
                    mutation_scale=pa.head_scale,
                    shrinkA=0,
                    shrinkB=0,
                    alpha=0.85,
                ),
                zorder=7,
            )
            self._annotation_artists.append(prev)

    def update_annotations(self, settings: PlotSettings) -> None:
        """Met à jour uniquement les annotations sans réinitialiser les axes ni le zoom."""
        if not self.all_axes:
            return
        palette = _THEMES[settings.theme]
        self._apply_annotations(settings, palette)

    def update_curve_highlight(
        self,
        selected_curve: Optional[str],
        theme: PlotThemeName = "Clair Moderne",
    ) -> None:
        """Met en évidence la courbe sélectionnée sans réinitialiser les axes ni le zoom."""
        if self._curve_halo is not None:
            try:
                self._curve_halo.remove()
            except ValueError:
                pass
            self._curve_halo = None

        accent = "#38BDF8" if theme == "Sombre Élégant" else "#2563EB"
        for curve, line, target_ax, orig_lw in self._curve_artists:
            if selected_curve is not None and curve.name == selected_curve:
                base_lw = orig_lw if orig_lw > 0 else 2.0
                line.set_linewidth(base_lw + 1.4 if orig_lw > 0 else 0.0)
                line.set_zorder(4.2)
                halo = target_ax.plot(
                    line.get_xdata(),
                    line.get_ydata(),
                    color=accent,
                    linewidth=base_lw + 6.0,
                    linestyle=line.get_linestyle(),
                    marker=line.get_marker(),
                    markersize=line.get_markersize() + 4.0 if line.get_marker() not in ("None", "", None) else 0,
                    alpha=0.28,
                    zorder=3.8,
                )[0]
                self._curve_halo = halo
            else:
                line.set_linewidth(orig_lw)
                line.set_zorder(2.0)

    def set_interval_highlight(
        self,
        interval: Optional[tuple[float, float]],
        theme: PlotThemeName = "Clair Moderne",
        saved_intervals: Optional[list[SavedInterval]] = None,
        active_color: Optional[str] = None,
    ) -> None:
        """Affiche ou met à jour les bandes d'intervalles conservés et l'intervalle actif."""
        for artist in self._interval_artists:
            try:
                artist.remove()
            except ValueError:
                pass
        self._interval_artists.clear()

        if saved_intervals:
            for sv in saved_intervals:
                lo, hi = (sv.x_min, sv.x_max) if sv.x_min <= sv.x_max else (sv.x_max, sv.x_min)
                col = sv.color or ("#38BDF8" if theme == "Sombre Élégant" else "#2563EB")
                span = self.axes.axvspan(lo, hi, color=col, alpha=0.14, zorder=1)
                line_left = self.axes.axvline(lo, color=col, linestyle="--", linewidth=1.3, alpha=0.85, zorder=4)
                line_right = self.axes.axvline(hi, color=col, linestyle="--", linewidth=1.3, alpha=0.85, zorder=4)
                self._interval_artists.extend([span, line_left, line_right])

        if interval is None:
            return

        low, high = min(interval), max(interval)
        if saved_intervals and any(
            abs(min(sv.x_min, sv.x_max) - low) <= 1e-12 and abs(max(sv.x_min, sv.x_max) - high) <= 1e-12
            for sv in saved_intervals
        ):
            return

        if active_color:
            accent = active_color
        else:
            accent = "#38BDF8" if theme == "Sombre Élégant" else "#2563EB"
        span = self.axes.axvspan(low, high, color=accent, alpha=0.14, zorder=1)
        line_left = self.axes.axvline(low, color=accent, linestyle="--", linewidth=1.3, alpha=0.85, zorder=4)
        line_right = self.axes.axvline(high, color=accent, linestyle="--", linewidth=1.3, alpha=0.85, zorder=4)
        self._interval_artists.extend([span, line_left, line_right])

    def export_figure(
        self,
        output_path: str | Path,
        fmt: Literal["png", "jpg", "svg"],
        dpi: int = 300,
        jpg_quality: int = 96,
    ) -> Path:
        """Exporte la figure courante en PNG haute résolution, JPG haute qualité ou SVG vectoriel."""
        path = Path(output_path)
        self._configure_svg_defaults()
        face = self.figure.patch.get_facecolor()

        if fmt == "svg":
            self.figure.savefig(
                path,
                format="svg",
                bbox_inches="tight",
                facecolor=face,
            )
            return path

        if fmt == "png":
            self.figure.savefig(
                path,
                format="png",
                dpi=dpi,
                bbox_inches="tight",
                facecolor=face,
            )
            return path

        if fmt == "jpg":
            # Rendu temporaire via buffer PNG haute résolution puis conversion Pillow RGB optimisée
            import io

            buf = io.BytesIO()
            self.figure.savefig(
                buf,
                format="png",
                dpi=dpi,
                bbox_inches="tight",
                facecolor=face,
            )
            buf.seek(0)
            with Image.open(buf) as img:
                rgb = img.convert("RGB")
                rgb.save(
                    path,
                    format="JPEG",
                    quality=jpg_quality,
                    subsampling=0,
                    optimize=True,
                    dpi=(dpi, dpi),
                )
            return path

        raise ValueError(f"Format d'export non supporté : {fmt}")
