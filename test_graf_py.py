"""Tests unitaires et de fumée GUI pour Graf_Py."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

import numpy as np
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from analysis import (
    compute_descriptive_stats,
    compute_interval_stats,
    compute_trendline,
    format_trendline_legend,
    format_trendline_report,
)
from csv_loader import extract_time_step_seconds, extract_unit, get_unit_display_label, load_csv
from plot_engine import CurveConfig, PlotEngine, PlotSettings
from ui_main import MainWindow


class GrafPyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_load_french_csv_and_headers(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        ds = load_csv(sample)
        self.assertEqual(ds.delimiter, ";")
        self.assertEqual(ds.decimal, ",")
        self.assertEqual(ds.row_count, 13)
        self.assertEqual(
            ds.column_names,
            [
                "Temps (s)",
                "Température Entrée (°C)",
                "Température Sortie (°C)",
                "Pression (bar)",
                "Débit (L/min)",
                "Puissance (W)",
            ],
        )
        self.assertTrue(all(ch.is_numeric for ch in ds.channels))

    def test_plot_and_exports_png_jpg_svg(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        ds = load_csv(sample)
        engine = PlotEngine()
        settings = PlotSettings(
            x_column="Temps (s)",
            title="Essai Thermique",
            curves=[
                CurveConfig(name="Température Entrée (°C)", color="#2563EB", visible=True),
                CurveConfig(name="Température Sortie (°C)", color="#DC2626", visible=True),
            ],
        )
        engine.render(ds, settings)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            png_path = engine.export_figure(tmp_dir / "out.png", fmt="png", dpi=300)
            jpg_path = engine.export_figure(tmp_dir / "out.jpg", fmt="jpg", dpi=300)
            svg_path = engine.export_figure(tmp_dir / "out.svg", fmt="svg")

            self.assertTrue(png_path.exists() and png_path.stat().st_size > 10_000)
            self.assertTrue(jpg_path.exists() and jpg_path.stat().st_size > 10_000)
            self.assertTrue(svg_path.exists() and "<svg" in svg_path.read_text(encoding="utf-8"))

            with Image.open(png_path) as im_png:
                self.assertGreater(im_png.width, 2000)
            with Image.open(jpg_path) as im_jpg:
                self.assertEqual(im_jpg.format, "JPEG")
                self.assertGreater(im_jpg.width, 2000)

    def test_gui_checkbox_table_and_stats(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        self.assertEqual(win.table_channels.rowCount(), 6)

        # Coche uniquement la voie "Puissance (W)" (ligne 5)
        win._set_all_visible_checked(False)
        item = win.table_channels.item(5, 0)
        self.assertIsNotNone(item)
        item.setCheckState(Qt.CheckState.Checked)
        win._render_plot()

        self.assertEqual(win.table_stats.rowCount(), 1)
        self.assertEqual(win.table_stats.item(0, 0).text(), "Puissance (W)")

        stats = compute_descriptive_stats("Puissance (W)", win.dataset.dataframe["Puissance (W)"].to_numpy())
        self.assertIsNotNone(stats)
        self.assertAlmostEqual(stats.minimum, 450.0)
        self.assertAlmostEqual(stats.maximum, 643.8)
        win.close()

    def test_interval_stats_and_slope(self) -> None:
        x = np.array([0.0, 2.0, 4.0, 6.0, 8.0, 10.0])
        y = 3.0 * x + 5.0  # pente exacte = 3.0
        res = compute_interval_stats("Test", x, y, x_min=2.0, x_max=8.0)
        self.assertEqual(res.point_count, 4)
        self.assertAlmostEqual(res.minimum, 11.0)
        self.assertAlmostEqual(res.maximum, 29.0)
        self.assertAlmostEqual(res.mean, 20.0)
        self.assertIsNotNone(res.slope)
        self.assertAlmostEqual(res.slope, 3.0, places=6)
        self.assertIsNotNone(res.r_squared)
        self.assertAlmostEqual(res.r_squared, 1.0, places=6)

    def test_gui_interval_selection_and_clipboard(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.btn_interval_mode.setChecked(True)

        ax = win.plot_engine.axes
        win._on_mouse_press(SimpleNamespace(inaxes=ax, button=1, xdata=10.0, ydata=30.0))
        win._on_mouse_move(SimpleNamespace(inaxes=ax, xdata=30.0, ydata=50.0))
        win._on_mouse_release(SimpleNamespace(inaxes=ax, button=1, xdata=30.0, ydata=50.0))

        self.assertTrue(win.interval_dialog.isVisible())
        self.assertTrue(win.btn_show_interval_popup.isEnabled())

        text = win.interval_dialog.txt_interval_results.toPlainText()
        lines = text.splitlines()
        self.assertIn("[10 - 30];Nombre de points;5", lines[0])
        self.assertEqual(lines[2], "Voie;Moyenne;Min;Max;Pente;R²")
        data_cols = lines[3].split(";")
        self.assertEqual(len(data_cols), 6)
        self.assertEqual(data_cols[0], "Température Entrée (°C)")
        self.assertTrue(win.interval_dialog.btn_copy_interval.isEnabled())

        win.copy_interval_to_clipboard()
        self.assertEqual(QApplication.clipboard().text(), text)

        self.assertGreater(len(win.plot_engine._interval_artists), 0)
        win.interval_dialog.btn_clear_interval.click()
        self.assertFalse(win.interval_dialog.isVisible())
        self.assertFalse(win.btn_show_interval_popup.isEnabled())
        self.assertEqual(len(win.plot_engine._interval_artists), 0)
        self.assertIsNone(win.selected_interval)
        self.assertEqual(win.interval_dialog.txt_interval_results.toPlainText(), "")
        self.assertFalse(win.interval_dialog.btn_copy_interval.isEnabled())
        win.close()

    def test_unit_extraction_and_auto_y_axes(self) -> None:
        self.assertEqual(extract_unit("Elément Chauffant 1 (°C)"), "°C")
        self.assertEqual(extract_unit("Puissance (W)"), "W")
        self.assertEqual(extract_unit("Débit (L/min)"), "L/min")
        self.assertEqual(extract_unit("Sonde A (haut) (°C)"), "°C")
        self.assertEqual(extract_unit("Sans unité"), "")

        sample = Path(__file__).parent / "exemple_mesures.csv"
        ds = load_csv(sample)
        by_name = {ch.name: ch for ch in ds.channels}
        self.assertEqual(by_name["Température Entrée (°C)"].unit, "°C")
        self.assertEqual(by_name["Température Sortie (°C)"].unit, "°C")
        self.assertEqual(by_name["Température Entrée (°C)"].default_y_axis, "y1")
        self.assertEqual(by_name["Température Sortie (°C)"].default_y_axis, "y1")
        self.assertEqual(by_name["Pression (bar)"].default_y_axis, "y2")
        self.assertEqual(by_name["Débit (L/min)"].default_y_axis, "y3")
        self.assertEqual(by_name["Puissance (W)"].default_y_axis, "y4")

    def test_large_30_column_csv_and_multi_axis_plot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "large_30cols.csv"
            headers = ["Temps (s)"]
            for i in range(1, 16):
                headers.append(f"Elément Chauffant {i} (°C)")
            for i in range(1, 9):
                headers.append(f"Puissance {i} (W)")
            for i in range(1, 7):
                headers.append(f"Débit {i} (L/min)")
            # Total : 1 + 15 + 8 + 6 = 30 colonnes, 400 lignes
            lines = [";".join(headers)]
            for row in range(400):
                t = row * 0.5
                vals = [f"{t:.1f}".replace(".", ",")]
                vals.extend(f"{20 + 0.1 * row + 0.2 * i:.2f}".replace(".", ",") for i in range(1, 16))
                vals.extend(f"{400 + 0.5 * row + 5 * i:.1f}".replace(".", ",") for i in range(1, 9))
                vals.extend(f"{10 + 0.01 * row + 0.1 * i:.2f}".replace(".", ",") for i in range(1, 7))
                lines.append(";".join(vals))
            csv_path.write_text("\n".join(lines), encoding="utf-8")

            win = MainWindow(initial_csv=csv_path)
            self.assertEqual(win.table_channels.rowCount(), 30)
            self.assertEqual(win.curve_axes["Elément Chauffant 1 (°C)"], "y1")
            self.assertEqual(win.curve_axes["Puissance 1 (W)"], "y2")
            self.assertEqual(win.curve_axes["Débit 1 (L/min)"], "y3")

            # Cocher les 29 voies de mesure sur 3 axes Y (y1, y2, y3)
            win._set_all_visible_checked(True)
            # Décocher Temps (s) si coché, pour garder uniquement les voies Y
            win.curve_checked["Temps (s)"] = False
            win._render_plot()

            self.assertEqual(len(win.plot_engine.all_axes), 3)
            self.assertEqual(win.plot_engine.all_axes[0].get_ylabel(), "Température (°C)")
            self.assertEqual(win.plot_engine.all_axes[1].get_ylabel(), "Puissance (W)")
            self.assertEqual(win.plot_engine.all_axes[2].get_ylabel(), "Débit (L/min)")
            self.assertEqual(get_unit_display_label("bar"), "Pression (bar)")
            self.assertEqual(get_unit_display_label("l/min."), "Débit (l/min.)")

            # Vérifier la légende déplaçable + menu contextuel (position, taille, couleur)
            leg = win.plot_engine.legend_obj
            self.assertIsNotNone(leg)
            self.assertTrue(leg.get_draggable())

            menu = win._build_legend_menu()
            self.assertGreater(len(menu.actions()), 0)
            win._set_legend_position("outside top")
            win._set_legend_font_size(11.0)
            win.legend_font_color = "#DC2626"
            win._render_plot()
            leg_updated = win.plot_engine.legend_obj
            self.assertIsNotNone(leg_updated)
            self.assertAlmostEqual(leg_updated.get_texts()[0].get_fontsize(), 11.0)
            self.assertEqual(leg_updated.get_texts()[0].get_color(), "#DC2626")

            # Vérifier la sélection d'intervalle même quand event.inaxes est l'axe twinx du dessus
            top_ax = win.plot_engine.all_axes[-1]
            win.btn_interval_mode.setChecked(True)
            win._on_mouse_press(SimpleNamespace(inaxes=top_ax, button=1, xdata=20.0, ydata=12.0))
            win._on_mouse_move(SimpleNamespace(inaxes=top_ax, xdata=60.0, ydata=12.0, x=200.0, y=200.0))
            win._on_mouse_release(SimpleNamespace(inaxes=top_ax, button=1, xdata=60.0, ydata=12.0))
            self.assertTrue(win.interval_dialog.isVisible())
            self.assertIn("[20 - 60];Nombre de points;81", win.interval_dialog.txt_interval_results.toPlainText())

            svg_out = Path(tmp) / "multi_axes.svg"
            win.plot_engine.export_figure(svg_out, fmt="svg")
            self.assertTrue(svg_out.exists() and "<svg" in svg_out.read_text(encoding="utf-8"))

            # Vérifier l'assortiment des couleurs par axe et la variation de tons
            y1_colors = [win.curve_colors[f"Elément Chauffant {i} (°C)"] for i in range(1, 16)]
            y2_colors = [win.curve_colors[f"Puissance {i} (W)"] for i in range(1, 9)]
            y3_colors = [win.curve_colors[f"Débit {i} (L/min)"] for i in range(1, 7)]
            self.assertEqual(len(set(y1_colors)), 15)
            self.assertEqual(len(set(y2_colors)), 8)
            self.assertEqual(len(set(y3_colors)), 6)

            for c in y1_colors:
                r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
                self.assertGreater(b, r)
            for c in y2_colors:
                r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
                self.assertGreater(r, b)
            for c in y3_colors:
                r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
                self.assertGreater(g, r)

            # Déplacer Puissance 1 (W) sur y1 -> sa couleur doit passer dans la famille bleue
            win._on_curve_axis_changed("Puissance 1 (W)", "y1")
            moved = win.curve_colors["Puissance 1 (W)"]
            mr, mg, mb = int(moved[1:3], 16), int(moved[3:5], 16), int(moved[5:7], 16)
            self.assertGreater(mb, mr)
            win.close()

    def test_pdt_time_step_exclusion_and_hours_x_axis(self) -> None:
        self.assertEqual(extract_time_step_seconds("Pas de temps (1 pdt=10 s)"), 10.0)
        self.assertEqual(extract_time_step_seconds("Mesure (1 pdt = 5,5 s)"), 5.5)
        self.assertEqual(extract_time_step_seconds("Cycle (1 pdt=2 min)"), 120.0)
        self.assertIsNone(extract_time_step_seconds("Elément Chauffant 1 (°C)"))

        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "pdt_test.csv"
            lines = ["Pas de temps (1 pdt=60 s);Elément Chauffant 1 (°C);Puissance (W)"]
            for i in range(61):  # 0..60 min = 0..1 heure
                lines.append(f"{i};{20.0 + i * 0.5:.2f};{500.0 + i * 2.0:.1f}")
            csv_path.write_text("\n".join(lines), encoding="utf-8")

            win = MainWindow(initial_csv=csv_path)
            self.assertEqual(win.dataset.time_step_seconds, 60.0)
            self.assertEqual(win.spin_pdt_seconds.value(), 60.0)

            # La 1ère colonne (pas de temps) ne doit pas être traçable ni cochable
            chk0 = win.table_channels.item(0, 0)
            self.assertFalse(bool(chk0.flags() & Qt.ItemFlag.ItemIsUserCheckable))
            win._set_all_visible_checked(True)
            self.assertFalse(win.curve_checked["Pas de temps (1 pdt=60 s)"])

            # Mode heures activé -> X va de 0 à 1.0 h et l'axe X affiche "Temps (heure)"
            win.chk_x_hours.setChecked(True)
            win._render_plot()
            ax_x = win.plot_engine.axes
            self.assertEqual(ax_x.get_xlabel(), "Temps (heure)")
            line_x = ax_x.get_lines()[0].get_xdata()
            self.assertAlmostEqual(float(line_x[0]), 0.0, places=6)
            self.assertAlmostEqual(float(line_x[-1]), 1.0, places=6)

            # Vérifier la répartition compacte des colonnes fixes pour laisser de la place aux noms
            self.assertEqual(win.table_channels.columnWidth(0), 34)
            self.assertEqual(win.table_channels.columnWidth(1), 38)
            win.close()

    def test_legend_actions_preserve_axes_and_context_menu_only_on_legend(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()

        # Simuler un zoom / modification manuelle des limites X et Y sur deux axes
        ax0 = win.plot_engine.all_axes[0]
        ax1 = win.plot_engine.all_axes[1]
        ax0.set_xlim(10.0, 45.0)
        ax0.set_ylim(22.0, 75.0)
        ax1.set_ylim(1.0, 2.0)

        # Actions sur la légende : aucune ne doit réinitialiser les limites des axes
        win._set_legend_position("outside top")
        win._set_legend_font_size(12.0)
        win.legend_font_color = "#1D4ED8"
        win._update_legend_only()
        win.chk_legend.setChecked(False)
        win.chk_legend.setChecked(True)

        self.assertEqual(tuple(round(v, 4) for v in ax0.get_xlim()), (10.0, 45.0))
        self.assertEqual(tuple(round(v, 4) for v in ax0.get_ylim()), (22.0, 75.0))
        self.assertEqual(tuple(round(v, 4) for v in ax1.get_ylim()), (1.0, 2.0))

        # Vérifier que le menu contextuel ne s'ouvre QUE sur un clic droit sur la légende
        win.canvas.draw()
        opened_count = 0

        def _fake_open() -> None:
            nonlocal opened_count
            opened_count += 1

        win._open_legend_context_menu = _fake_open  # type: ignore[method-assign]
        leg = win.plot_engine.legend_obj
        self.assertIsNotNone(leg)
        bbox = leg.get_window_extent(win.canvas.get_renderer())
        leg_cx = (bbox.x0 + bbox.x1) / 2.0
        leg_cy = (bbox.y0 + bbox.y1) / 2.0

        # Clic droit hors de la légende (dans la zone des courbes) -> ne doit pas ouvrir le menu légende,
        # mais doit ouvrir le menu contextuel du graphique (annotations)
        plot_menu_count = 0

        def _fake_plot_menu(_event, hit_curve=None) -> None:
            nonlocal plot_menu_count
            plot_menu_count += 1

        win._open_plot_context_menu = _fake_plot_menu  # type: ignore[method-assign]
        ax_bbox = ax0.get_window_extent(win.canvas.get_renderer())
        win._on_mouse_press(
            SimpleNamespace(
                button=3,
                inaxes=ax0,
                xdata=25.0,
                ydata=40.0,
                x=ax_bbox.x0 + 20.0,
                y=ax_bbox.y0 + 20.0,
            )
        )
        self.assertEqual(opened_count, 0)
        self.assertEqual(plot_menu_count, 1)

        # Clic droit sur la légende -> doit ouvrir uniquement le menu légende
        win._on_mouse_press(
            SimpleNamespace(
                button=3,
                inaxes=None,
                xdata=None,
                ydata=None,
                x=leg_cx,
                y=leg_cy,
            )
        )
        self.assertEqual(opened_count, 1)
        self.assertEqual(plot_menu_count, 1)
        win.close()

    def test_plot_context_menu_lines_and_text_annotations(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()

        ax0 = win.plot_engine.all_axes[0]
        ax0.set_xlim(5.0, 55.0)
        ax0.set_ylim(18.0, 88.0)

        plot_menu = win._build_plot_context_menu(25.0, {"y1": 50.0, "y2": 1.5})
        action_texts = [a.text() for a in plot_menu.actions() if a.text()]
        self.assertIn("Tracer une flèche (à la souris)...", action_texts)
        self.assertIn("Tracer une ligne verticale...", action_texts)
        self.assertIn("Tracer une ligne horizontale...", action_texts)
        self.assertIn("Ajouter une zone de texte...", action_texts)

        win.add_vertical_line(25.0, color="#EF4444", label="T0")
        win.add_horizontal_line(50.0, axis_key="y1", color="#10B981", label="Seuil")
        win.add_text_annotation(30.0, 60.0, "Zone stable", axis_key="y1", font_size=11.0)
        win.canvas.draw()

        # Zoom/pan doit être conservé après ajout d'annotations
        self.assertEqual(tuple(round(v, 4) for v in ax0.get_xlim()), (5.0, 55.0))
        self.assertEqual(tuple(round(v, 4) for v in ax0.get_ylim()), (18.0, 88.0))
        self.assertEqual(len(win.vlines), 1)
        self.assertEqual(len(win.hlines), 1)
        self.assertEqual(len(win.text_annotations), 1)
        self.assertEqual(len(win.plot_engine._text_artist_pairs), 1)

        # 1) Placement d'une flèche à la souris (clic-glisser)
        win.start_arrow_placement("y1")
        p1 = ax0.transData.transform((12.0, 30.0))
        p2 = ax0.transData.transform((22.0, 48.0))
        win._on_mouse_press(SimpleNamespace(inaxes=ax0, button=1, xdata=12.0, ydata=30.0, x=p1[0], y=p1[1]))
        win._on_mouse_move(SimpleNamespace(inaxes=ax0, xdata=22.0, ydata=48.0, x=p2[0], y=p2[1]))
        win._on_mouse_release(SimpleNamespace(inaxes=ax0, button=1, xdata=22.0, ydata=48.0, x=p2[0], y=p2[1]))
        self.assertEqual(len(win.arrows), 1)
        self.assertAlmostEqual(win.arrows[0].x1, 12.0, places=3)
        self.assertAlmostEqual(win.arrows[0].x2, 22.0, places=3)
        self.assertEqual(win.selected_annotation, ("arrow", 0))

        # 2) Déplacement à la souris de la pointe de la flèche
        win.canvas.draw()
        p2_new = ax0.transData.transform((28.0, 54.0))
        win._on_mouse_press(SimpleNamespace(inaxes=ax0, button=1, xdata=22.0, ydata=48.0, x=p2[0], y=p2[1]))
        win._on_mouse_move(SimpleNamespace(inaxes=ax0, xdata=28.0, ydata=54.0, x=p2_new[0], y=p2_new[1]))
        win._on_mouse_release(SimpleNamespace(inaxes=ax0, button=1, xdata=28.0, ydata=54.0, x=p2_new[0], y=p2_new[1]))
        self.assertAlmostEqual(win.arrows[0].x2, 28.0, places=2)
        self.assertAlmostEqual(win.arrows[0].y2, 54.0, places=2)
        self.assertAlmostEqual(win.arrows[0].x1, 12.0, places=2)

        # 3) Sélection et déplacement à la souris de la ligne verticale (X: 25 -> 35)
        vp1 = ax0.transData.transform((25.0, 35.0))
        vp2 = ax0.transData.transform((35.0, 35.0))
        win._on_mouse_press(SimpleNamespace(inaxes=ax0, button=1, xdata=25.0, ydata=35.0, x=vp1[0], y=vp1[1]))
        self.assertEqual(win.selected_annotation, ("vline", 0))
        win._on_mouse_move(SimpleNamespace(inaxes=ax0, xdata=35.0, ydata=35.0, x=vp2[0], y=vp2[1]))
        win._on_mouse_release(SimpleNamespace(inaxes=ax0, button=1, xdata=35.0, ydata=35.0, x=vp2[0], y=vp2[1]))
        self.assertAlmostEqual(win.vlines[0].x, 35.0, places=2)

        # 4) Sélection et déplacement à la souris de la ligne horizontale (Y: 50 -> 65)
        hp1 = ax0.transData.transform((15.0, 50.0))
        hp2 = ax0.transData.transform((15.0, 65.0))
        win._on_mouse_press(SimpleNamespace(inaxes=ax0, button=1, xdata=15.0, ydata=50.0, x=hp1[0], y=hp1[1]))
        self.assertEqual(win.selected_annotation, ("hline", 0))
        win._on_mouse_move(SimpleNamespace(inaxes=ax0, xdata=15.0, ydata=65.0, x=hp2[0], y=hp2[1]))
        win._on_mouse_release(SimpleNamespace(inaxes=ax0, button=1, xdata=15.0, ydata=65.0, x=hp2[0], y=hp2[1]))
        self.assertAlmostEqual(win.hlines[0].y, 65.0, places=2)

        # 5) Sélection et déplacement à la souris de la zone de texte
        win.canvas.draw()
        _, mpl_ann = win.plot_engine._text_artist_pairs[0]
        tb = mpl_ann.get_window_extent(win.canvas.get_renderer())
        tcx, tcy = (tb.x0 + tb.x1) / 2.0, (tb.y0 + tb.y1) / 2.0
        win._on_mouse_press(SimpleNamespace(inaxes=ax0, button=1, xdata=30.0, ydata=60.0, x=tcx, y=tcy))
        self.assertEqual(win.selected_annotation, ("text", 0))
        win._on_mouse_move(SimpleNamespace(inaxes=ax0, xdata=34.0, ydata=64.0, x=tcx + 30.0, y=tcy + 20.0))
        win._on_mouse_release(SimpleNamespace(inaxes=ax0, button=1, xdata=34.0, ydata=64.0, x=tcx + 30.0, y=tcy + 20.0))
        self.assertGreater(win.text_annotations[0].x, 30.0)
        self.assertGreater(win.text_annotations[0].y, 60.0)

        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "annotated.svg"
            win.plot_engine.export_figure(svg_path, fmt="svg")
            svg_txt = svg_path.read_text(encoding="utf-8")
            self.assertIn("Zone stable", svg_txt)
            self.assertIn("Seuil", svg_txt)

        win.clear_annotations()
        self.assertEqual(len(win.plot_engine._annotation_artists), 0)
        win.close()

    def test_curve_selection_and_right_click_shows_channel_name(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()

        ax0 = win.plot_engine.all_axes[0]
        ax0.set_xlim(0.0, 60.0)
        ax0.set_ylim(15.0, 90.0)

        # Récupérer un point exact sur la courbe "Pression (bar)" (tracée sur y2)
        target_entry = next(
            (e for e in win.plot_engine._curve_artists if e[0].name == "Pression (bar)"),
            None,
        )
        self.assertIsNotNone(target_entry)
        curve_cfg, line, target_ax, _ = target_entry
        xd = line.get_xdata()
        yd = line.get_ydata()
        pt_px = target_ax.transData.transform((float(xd[6]), float(yd[6])))

        # Survol de la courbe -> coord_label affiche le nom de la voie
        win._on_mouse_move(
            SimpleNamespace(
                inaxes=target_ax,
                xdata=float(xd[6]),
                ydata=float(yd[6]),
                x=float(pt_px[0]),
                y=float(pt_px[1]),
            )
        )
        self.assertIn("Voie : Pression (bar)", win.coord_label.text())
        self.assertIn("Y2 =", win.coord_label.text())
        self.assertIn("bar", win.coord_label.text())

        # Clic gauche sur la courbe -> sélection visuelle + ligne sélectionnée dans le tableau + zoom conservé
        win._on_mouse_press(
            SimpleNamespace(
                inaxes=target_ax,
                button=1,
                xdata=float(xd[6]),
                ydata=float(yd[6]),
                x=float(pt_px[0]),
                y=float(pt_px[1]),
            )
        )
        self.assertEqual(win.selected_curve, "Pression (bar)")
        self.assertIsNotNone(win.plot_engine._curve_halo)
        self.assertEqual(win.table_channels.currentRow(), 3)
        self.assertEqual(tuple(round(v, 4) for v in ax0.get_xlim()), (0.0, 60.0))
        self.assertEqual(tuple(round(v, 4) for v in ax0.get_ylim()), (15.0, 90.0))

        # Clic droit sur la courbe -> menu contextuel avec le nom de la voie
        captured_menus: list = []

        def _capture_plot_menu(event, hit_curve=None) -> None:
            x_val, y_by_axis = win._compute_click_coordinates(event)
            captured_menus.append(win._build_plot_context_menu(x_val, y_by_axis, hit_curve=hit_curve))

        win._open_plot_context_menu = _capture_plot_menu  # type: ignore[method-assign]
        win._on_mouse_press(
            SimpleNamespace(
                inaxes=target_ax,
                button=3,
                xdata=float(xd[6]),
                ydata=float(yd[6]),
                x=float(pt_px[0]),
                y=float(pt_px[1]),
            )
        )
        self.assertEqual(len(captured_menus), 1)
        menu_texts = [a.text() for a in captured_menus[0].actions() if a.text()]
        self.assertIn("Voie : Pression (bar)", menu_texts)
        self.assertIn("Changer la couleur de cette voie...", menu_texts)
        self.assertIn("Masquer cette courbe", menu_texts)
        win.close()

    def test_presentation_changes_preserve_axis_modifications(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()

        ax0 = win.plot_engine.axis_map["y1"]
        ax1 = win.plot_engine.axis_map["y2"]
        ax0.set_xlim(12.0, 48.0)
        ax0.set_ylim(25.0, 80.0)
        ax1.set_ylim(1.1, 2.2)

        # Modifications de présentation (titre, libellé X, thème, style tracé, épaisseur, grille)
        win.edit_title.setText("Essai modifié")
        win.edit_xlabel.setText("Durée personnalisée")
        win.combo_plot_theme.setCurrentText("Sombre Élégant")
        win.combo_line_mode.setCurrentText("Lignes + Points")
        win.spin_width.setValue(3.5)
        win.chk_grid.setChecked(False)
        win._update_presentation_only()

        self.assertEqual(win.plot_engine.axes.get_title(), "Essai modifié")
        self.assertEqual(win.plot_engine.axes.get_xlabel(), "Durée personnalisée")
        self.assertEqual(tuple(round(v, 4) for v in ax0.get_xlim()), (12.0, 48.0))
        self.assertEqual(tuple(round(v, 4) for v in ax0.get_ylim()), (25.0, 80.0))
        self.assertEqual(tuple(round(v, 4) for v in ax1.get_ylim()), (1.1, 2.2))

        # Même lors d'un re-render complet (ex: cocher une voie supplémentaire), les limites modifiées restent préservées
        win.curve_checked["Puissance (W)"] = True
        win._render_plot()
        ax0_after = win.plot_engine.axis_map["y1"]
        ax1_after = win.plot_engine.axis_map["y2"]
        self.assertEqual(tuple(round(v, 4) for v in ax0_after.get_xlim()), (12.0, 48.0))
        self.assertEqual(tuple(round(v, 4) for v in ax0_after.get_ylim()), (25.0, 80.0))
        self.assertEqual(tuple(round(v, 4) for v in ax1_after.get_ylim()), (1.1, 2.2))
        win.close()

    def test_trendlines_math_models_and_equations(self) -> None:
        x = np.linspace(0.0, 10.0, 21)

        # 1) Linéaire exacte : y = 2.5*x + 10
        tr_lin = compute_trendline("VoieLin", x, 2.5 * x + 10.0, "linear")
        self.assertIsNotNone(tr_lin.r_squared)
        self.assertAlmostEqual(tr_lin.r_squared, 1.0, places=6)
        self.assertIn("2.5·x", tr_lin.equation_label)
        self.assertIn("10", tr_lin.equation_label)

        # 2) Polynomiale degré 2 exacte : y = 0.5*x² - 3*x + 4
        tr_poly = compute_trendline("VoiePoly", x, 0.5 * x**2 - 3.0 * x + 4.0, "polynomial", degree=2)
        self.assertIsNotNone(tr_poly.r_squared)
        self.assertAlmostEqual(tr_poly.r_squared, 1.0, places=6)
        self.assertIn("x²", tr_poly.equation_label)

        # 3) Exponentielle exacte : y = 5 * exp(0.2 * x)
        tr_exp = compute_trendline("VoieExp", x, 5.0 * np.exp(0.2 * x), "exponential")
        self.assertIsNotNone(tr_exp.r_squared)
        self.assertAlmostEqual(tr_exp.r_squared, 1.0, places=5)
        self.assertIn("e^(", tr_exp.equation_label)

        # Exponentielle sur valeurs <= 0 -> ValueError explicite
        with self.assertRaises(ValueError):
            compute_trendline("VoieNeg", x, -np.ones_like(x), "exponential")

        # 4) Moyenne mobile
        y_noisy = 2.0 * x + np.sin(x)
        tr_ma = compute_trendline("VoieMA", x, y_noisy, "moving_average", window=5)
        self.assertEqual(len(tr_ma.y_values), len(x))
        self.assertIsNotNone(tr_ma.r_squared)
        self.assertGreater(tr_ma.r_squared, 0.9)
        self.assertIn("n = 5", tr_ma.equation_label)

        # 5) Constante de temps capacitive (charge / montée : y0=20, y_inf=80, tau=15 s)
        t = np.linspace(10.0, 110.0, 60)
        y_charge = 80.0 + (20.0 - 80.0) * np.exp(-(t - 10.0) / 15.0)
        tr_tau_up = compute_trendline("Charge", t, y_charge, "time_constant", x_unit="s")
        self.assertIsNotNone(tr_tau_up.tau)
        self.assertAlmostEqual(tr_tau_up.tau, 15.0, places=3)
        self.assertAlmostEqual(tr_tau_up.y0, 20.0, places=3)
        self.assertAlmostEqual(tr_tau_up.y_inf, 80.0, places=3)
        self.assertAlmostEqual(tr_tau_up.r_squared, 1.0, places=5)
        self.assertIsNotNone(tr_tau_up.tau_point)
        self.assertAlmostEqual(float(tr_tau_up.tau_point[0]), 25.0, places=3)
        self.assertIn("τ = 15 s", tr_tau_up.equation_label)
        self.assertIn("3τ = 45 s", tr_tau_up.equation_label)
        self.assertEqual(format_trendline_legend(tr_tau_up), "Charge [τ(63.2%)=15 s]")
        self.assertEqual(MainWindow._extract_x_unit("/ [Temps (s)]"), "s")
        self.assertEqual(MainWindow._extract_x_unit("/ [Temps (heure)]"), "h")

        # 6) Constante de temps capacitive (décharge / refroidissement : y0=90, y_inf=25, tau=22 s)
        y_discharge = 25.0 + (90.0 - 25.0) * np.exp(-(t - 10.0) / 22.0)
        tr_tau_dn = compute_trendline("Decharge", t, y_discharge, "time_constant", x_unit="s")
        self.assertAlmostEqual(tr_tau_dn.tau, 22.0, places=3)
        self.assertAlmostEqual(tr_tau_dn.y_inf, 25.0, places=3)
        self.assertAlmostEqual(tr_tau_dn.r_squared, 1.0, places=5)

        # Formatage tableur français (';' et ',')
        report = format_trendline_report([tr_lin, tr_poly, tr_exp, tr_ma, tr_tau_up], decimal_sep=",")
        self.assertIn("Voie;Type;Équation;R²;Points;Portée", report)
        self.assertIn("VoieExp;Exponentielle;", report)
        self.assertIn("Charge;Constante de temps τ;", report)
        self.assertIn("1,0000", report)

    def test_gui_trendlines_multi_axis_zoom_preservation_and_clipboard(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()

        ax1 = win.plot_engine.axis_map["y1"]
        ax2 = win.plot_engine.axis_map["y2"]
        ax1.set_xlim(5.0, 55.0)
        ax1.set_ylim(20.0, 85.0)
        ax2.set_ylim(1.0, 2.5)

        res1 = win.add_trendline("Température Entrée (°C)", "linear", show_error=False)
        res2 = win.add_trendline("Pression (bar)", "polynomial", degree=2, show_error=False)
        self.assertIsNotNone(res1)
        self.assertIsNotNone(res2)
        self.assertEqual(res1.y_axis, "y1")
        self.assertEqual(res2.y_axis, "y2")
        self.assertEqual(win.btn_trendlines.text(), "Tendances (2)")
        self.assertEqual(win.trendlines_dialog.table_trends.rowCount(), 2)
        # 2 courbes de tendance + 1 encadré texte Équation/R²
        self.assertEqual(len(win.plot_engine._trendline_artists), 3)
        # Les courbes de tendance doivent être au-dessus de la courbe sélectionnée (zorder > 4.2)
        trend_line = win.plot_engine._trendline_artists[0]
        self.assertGreater(trend_line.get_zorder(), 4.5)
        self.assertTrue(bool(trend_line.get_path_effects()))

        # Tendance calculée sur la zone zoomée visible (xlim=[5, 55])
        res_vis = win.add_trendline("Température Entrée (°C)", "linear", scope="visible", show_error=False)
        self.assertIsNotNone(res_vis)
        self.assertEqual(res_vis.scope, "visible")
        self.assertLess(res_vis.point_count, win.dataset.row_count)

        # Conservation stricte des limites modifiées sur y1 et y2
        self.assertEqual(tuple(round(v, 4) for v in ax1.get_xlim()), (5.0, 55.0))
        self.assertEqual(tuple(round(v, 4) for v in ax1.get_ylim()), (20.0, 85.0))
        self.assertEqual(tuple(round(v, 4) for v in ax2.get_ylim()), (1.0, 2.5))

        # Masquer l'encadré Équation & R² garde les 3 courbes et les zooms
        win.set_show_trendline_equations(False)
        self.assertEqual(len(win.plot_engine._trendline_artists), 3)
        self.assertEqual(tuple(round(v, 4) for v in ax1.get_xlim()), (5.0, 55.0))

        # Copie presse-papiers tableur
        win.copy_trendlines_to_clipboard()
        clip = QApplication.clipboard().text()
        self.assertIn("Température Entrée (°C);Linéaire;", clip)
        self.assertIn("Pression (bar);Polynomiale (deg. 2);", clip)
        self.assertIn(";Zone zoomée", clip)

        # Menu contextuel sur une courbe propose le sous-menu Courbe de tendance (adapté au zoom)
        target_cfg = win.plot_engine._curve_artists[0][0]
        menu = win._build_plot_context_menu(10.0, {"y1": 40.0, "y2": 1.5}, hit_curve=(target_cfg, 40.0))
        titles = [a.text() for a in menu.actions()]
        self.assertIn("Courbe de tendance", titles)
        trend_sub = next(a.menu() for a in menu.actions() if a.text() == "Courbe de tendance")
        self.assertTrue(any("(zone zoomée)" in a.text() for a in trend_sub.actions()))

        # Suppression unitaire et totale
        win.remove_trendline(0)
        self.assertEqual(len(win.trendline_results), 2)
        win.clear_trendlines()
        self.assertEqual(len(win.trendline_results), 0)
        self.assertEqual(len(win.plot_engine._trendline_artists), 0)
        self.assertEqual(win.btn_trendlines.text(), "Tendances")
        win.close()

    def test_home_and_auto_axes_reset_all_y_axes_after_zoom_and_trendlines(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()

        ax1 = win.plot_engine.axis_map["y1"]
        ax2 = win.plot_engine.axis_map["y2"]
        full_xlim = tuple(float(v) for v in ax1.get_xlim())
        full_y1 = tuple(float(v) for v in ax1.get_ylim())
        full_y2 = tuple(float(v) for v in ax2.get_ylim())

        # Simulation de zooms successifs ("loupe") + ajouts de tendances + re-render
        ax1.set_xlim(10.0, 45.0)
        ax1.set_ylim(25.0, 60.0)
        ax2.set_ylim(1.10, 1.55)
        win.toolbar.push_current()

        win.add_trendline("Température Entrée (°C)", "time_constant", scope="visible", show_error=False)
        win.add_trendline("Pression (bar)", "linear", scope="visible", show_error=False)

        # Ajout d'une voie supplémentaire (re-render complet tout en étant zoomé)
        win.curve_checked["Puissance (W)"] = True
        win._render_plot()

        # Nouveau zoom sur les 3 axes actifs
        power_ax_key = win.curve_axes["Puissance (W)"]
        win.plot_engine.axis_map["y1"].set_xlim(15.0, 35.0)
        win.plot_engine.axis_map["y1"].set_ylim(30.0, 50.0)
        win.plot_engine.axis_map["y2"].set_ylim(1.15, 1.40)
        win.plot_engine.axis_map[power_ax_key].set_ylim(460.0, 500.0)
        win.toolbar.push_current()

        # 1) Bouton Home -> doit réinitialiser X et TOUS les axes Y
        win.toolbar.home()
        for a, b in zip(win.plot_engine.axis_map["y1"].get_xlim(), full_xlim):
            self.assertAlmostEqual(a, b, places=5)
        for a, b in zip(win.plot_engine.axis_map["y1"].get_ylim(), full_y1):
            self.assertAlmostEqual(a, b, places=5)
        for a, b in zip(win.plot_engine.axis_map["y2"].get_ylim(), full_y2):
            self.assertAlmostEqual(a, b, places=5)
        y_pow_after_home = win.plot_engine.axis_map[power_ax_key].get_ylim()
        self.assertLess(y_pow_after_home[0], 455.0)
        self.assertGreater(y_pow_after_home[1], 510.0)

        # 2) Re-zoom puis bouton Auto-axes -> doit aussi réinitialiser X et TOUS les axes Y
        win.plot_engine.axis_map["y1"].set_xlim(15.0, 35.0)
        win.plot_engine.axis_map["y1"].set_ylim(30.0, 50.0)
        win.plot_engine.axis_map["y2"].set_ylim(1.15, 1.40)
        win._reassign_axes_from_units()

        for a, b in zip(win.plot_engine.axis_map["y1"].get_xlim(), full_xlim):
            self.assertAlmostEqual(a, b, places=5)
        for a, b in zip(win.plot_engine.axis_map["y1"].get_ylim(), full_y1):
            self.assertAlmostEqual(a, b, places=5)
        for a, b in zip(win.plot_engine.axis_map["y2"].get_ylim(), full_y2):
            self.assertAlmostEqual(a, b, places=5)
        win.close()

    def test_rename_channel_display_name_updates_plot_and_preserves_zoom(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()

        ax1 = win.plot_engine.axis_map["y1"]
        ax1.set_xlim(10.0, 45.0)
        ax1.set_ylim(22.0, 75.0)

        # La colonne 2 ("Nom de la voie") de "Température Entrée (°C)" (ligne 1) doit être éditable
        name_item = win.table_channels.item(1, 2)
        self.assertIsNotNone(name_item)
        self.assertTrue(bool(name_item.flags() & Qt.ItemFlag.ItemIsEditable))

        # Renommage de la voie pour affichage sur le graphique
        name_item.setText("T_entrée_renommée (°C)")
        self.assertEqual(win._get_display_name("Température Entrée (°C)"), "T_entrée_renommée (°C)")

        # Légende et artiste mis à jour, zoom conservé
        leg_texts = [t.get_text() for t in win.plot_engine.legend_obj.get_texts()]
        self.assertIn("T_entrée_renommée (°C)", leg_texts)
        self.assertEqual(tuple(round(v, 4) for v in ax1.get_xlim()), (10.0, 45.0))
        self.assertEqual(tuple(round(v, 4) for v in ax1.get_ylim()), (22.0, 75.0))

        # Tableau statistiques mis à jour avec le nom renommé
        self.assertEqual(win.table_stats.item(0, 0).text(), "T_entrée_renommée (°C)")

        # Champ vidé -> retour automatique au nom d'origine du CSV
        name_item.setText("   ")
        self.assertEqual(name_item.text(), "Température Entrée (°C)")
        self.assertEqual(win._get_display_name("Température Entrée (°C)"), "Température Entrée (°C)")
        win.close()

    def test_publication_scientifique_dark_grey_axes_and_english_labels(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        # Cocher toutes les voies pour tester °C, bar, L/min et W
        for ch in win.dataset.channels:
            if ch.is_numeric and ch.name != "Temps (s)":
                win.curve_checked[ch.name] = True
        win._render_plot()

        # Passage au style "Publication Scientifique"
        win.combo_plot_theme.setCurrentText("Publication Scientifique")
        win._update_presentation_only()

        ax1 = win.plot_engine.axis_map["y1"]
        ax2 = win.plot_engine.axis_map["y2"]
        ax3 = win.plot_engine.axis_map["y3"]
        ax4 = win.plot_engine.axis_map["y4"]

        self.assertEqual(ax1.get_ylabel(), "Temperature (°C)")
        self.assertEqual(ax2.get_ylabel(), "Pressure (bar)")
        self.assertEqual(ax3.get_ylabel(), "Flow rate (L/min)")
        self.assertEqual(ax4.get_ylabel(), "Power (W)")
        self.assertEqual(ax1.get_xlabel(), "Time (s)")

        # Tous les axes Y doivent être en gris foncé (#374151)
        from matplotlib.colors import to_hex

        self.assertEqual(to_hex(ax1.spines["left"].get_edgecolor()), "#374151")
        self.assertEqual(to_hex(ax2.spines["right"].get_edgecolor()), "#374151")
        self.assertEqual(to_hex(ax3.spines["right"].get_edgecolor()), "#374151")
        self.assertEqual(to_hex(ax4.spines["right"].get_edgecolor()), "#374151")
        self.assertEqual(to_hex(ax1.yaxis.label.get_color()), "#374151")
        self.assertEqual(to_hex(ax2.yaxis.label.get_color()), "#374151")

        # En mode heures -> "Time (h)"
        win.chk_x_hours.setChecked(True)
        win._render_plot()
        self.assertEqual(win.plot_engine.axes.get_xlabel(), "Time (h)")

        # Retour au style "Clair Moderne" -> libellés français restaurés
        win.combo_plot_theme.setCurrentText("Clair Moderne")
        win._update_presentation_only()
        self.assertEqual(win.plot_engine.axis_map["y1"].get_ylabel(), "Température (°C)")
        self.assertEqual(win.plot_engine.axis_map["y2"].get_ylabel(), "Pression (bar)")
        self.assertEqual(win.plot_engine.axes.get_xlabel(), "Temps (heure)")
        win.close()

    def test_y_axis_context_menu_typography_global_and_default_1px_width(self) -> None:
        from matplotlib.colors import to_hex

        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()

        # 1) Épaisseur par défaut des tracés = 1.0 px
        self.assertEqual(win.spin_width.value(), 1.0)
        for _, line, _, lw in win.plot_engine._curve_artists:
            self.assertAlmostEqual(lw, 1.0, places=5)
            self.assertAlmostEqual(line.get_linewidth(), 1.0, places=5)

        ax1 = win.plot_engine.axis_map["y1"]
        ax2 = win.plot_engine.axis_map["y2"]
        ax1.set_xlim(10.0, 45.0)
        ax1.set_ylim(22.0, 75.0)
        ax2.set_ylim(1.05, 1.80)
        win.canvas.draw()

        orig_y1_color = to_hex(ax1.yaxis.label.get_color())
        orig_y2_color = to_hex(ax2.yaxis.label.get_color())
        self.assertNotEqual(orig_y1_color, orig_y2_color)

        # 2) Détection du clic droit sur y1 (hors intérieur du graphe) et sur y2
        renderer = win.canvas.get_renderer()
        bbox_y1 = ax1.yaxis.get_tightbbox(renderer)
        bbox_y2 = ax2.yaxis.get_tightbbox(renderer)
        ev_y1 = SimpleNamespace(
            inaxes=None,
            button=3,
            x=float((bbox_y1.x0 + bbox_y1.x1) / 2.0),
            y=float((bbox_y1.y0 + bbox_y1.y1) / 2.0),
        )
        ev_y2 = SimpleNamespace(
            inaxes=None,
            button=3,
            x=float((bbox_y2.x0 + bbox_y2.x1) / 2.0),
            y=float((bbox_y2.y0 + bbox_y2.y1) / 2.0),
        )
        self.assertEqual(win._hit_test_y_axis(ev_y1), "y1")
        self.assertEqual(win._hit_test_y_axis(ev_y2), "y2")

        # Le menu contextuel d'axe propose police, taille des titres et taille des valeurs
        axis_menu = win._build_axis_context_menu("y1")
        menu_titles = [a.text() for a in axis_menu.actions()]
        self.assertIn("Police des axes", menu_titles)
        self.assertIn("Taille des titres d'axes", menu_titles)
        self.assertIn("Taille des valeurs (graduations)", menu_titles)

        # 3) Application de la police et des tailles à TOUS les axes sans changer les couleurs ni le zoom
        win._set_axis_font_family("Arial")
        win._set_axis_label_size(14.0)
        win._set_axis_tick_size(11.0)
        win.canvas.draw()

        self.assertAlmostEqual(ax1.yaxis.label.get_fontsize(), 14.0, places=3)
        self.assertAlmostEqual(ax2.yaxis.label.get_fontsize(), 14.0, places=3)
        self.assertAlmostEqual(ax1.xaxis.label.get_fontsize(), 14.0, places=3)
        self.assertIn("Arial", ax1.yaxis.label.get_fontfamily())
        self.assertIn("Arial", ax2.yaxis.label.get_fontfamily())
        self.assertIn("Arial", ax1.xaxis.label.get_fontfamily())
        self.assertAlmostEqual(ax1.get_yticklabels()[0].get_fontsize(), 11.0, places=3)
        self.assertAlmostEqual(ax2.get_yticklabels()[0].get_fontsize(), 11.0, places=3)
        self.assertAlmostEqual(ax1.get_xticklabels()[0].get_fontsize(), 11.0, places=3)

        # Couleurs de chaque axe strictement préservées
        self.assertEqual(to_hex(ax1.yaxis.label.get_color()), orig_y1_color)
        self.assertEqual(to_hex(ax2.yaxis.label.get_color()), orig_y2_color)

        # Limites zoomées strictement préservées
        self.assertEqual(tuple(round(v, 4) for v in ax1.get_xlim()), (10.0, 45.0))
        self.assertEqual(tuple(round(v, 4) for v in ax1.get_ylim()), (22.0, 75.0))
        self.assertEqual(tuple(round(v, 4) for v in ax2.get_ylim()), (1.05, 1.80))
        win.close()

    def test_multi_color_saved_intervals_and_auto_keep(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()
        ax = win.plot_engine.axes

        # 1) Premier intervalle (bleu par défaut) via mode sélection
        win.btn_interval_mode.setChecked(True)
        win._on_mouse_press(SimpleNamespace(inaxes=ax, button=1, xdata=5.0, ydata=30.0, x=50.0, y=50.0))
        win._on_mouse_move(SimpleNamespace(inaxes=ax, button=1, xdata=20.0, ydata=30.0, x=150.0, y=50.0))
        win._on_mouse_release(SimpleNamespace(inaxes=ax, button=1, xdata=20.0, ydata=30.0, x=150.0, y=50.0))
        self.assertEqual(win.selected_interval, (5.0, 20.0))
        self.assertEqual(win.active_interval_color, "#2563EB")

        # Conservation manuelle du 1er intervalle -> couleur suivante préparée, pas de double tracé
        saved1 = win.keep_current_interval()
        self.assertIsNotNone(saved1)
        self.assertEqual(saved1.color, "#2563EB")
        self.assertEqual(len(win.saved_intervals), 1)
        self.assertEqual(len(win.plot_engine._interval_artists), 3)  # 1 span + 2 lignes
        self.assertNotEqual(win.active_interval_color, "#2563EB")

        # 2) Deuxième intervalle -> tracé dans une nouvelle couleur tout en conservant le 1er
        win._on_mouse_press(SimpleNamespace(inaxes=ax, button=1, xdata=25.0, ydata=30.0, x=200.0, y=50.0))
        win._on_mouse_move(SimpleNamespace(inaxes=ax, button=1, xdata=40.0, ydata=30.0, x=300.0, y=50.0))
        win._on_mouse_release(SimpleNamespace(inaxes=ax, button=1, xdata=40.0, ydata=30.0, x=300.0, y=50.0))
        self.assertEqual(win.selected_interval, (25.0, 40.0))
        color2 = win.active_interval_color
        self.assertNotEqual(color2, saved1.color)
        self.assertEqual(len(win.plot_engine._interval_artists), 6)  # 2 intervalles visibles

        # 3) Mode conservation automatique -> un 3e glisser conserve le 2e et utilise une 3e couleur
        win.interval_dialog.chk_keep_intervals.setChecked(True)
        win._on_mouse_press(SimpleNamespace(inaxes=ax, button=1, xdata=45.0, ydata=30.0, x=350.0, y=50.0))
        win._on_mouse_move(SimpleNamespace(inaxes=ax, button=1, xdata=55.0, ydata=30.0, x=420.0, y=50.0))
        win._on_mouse_release(SimpleNamespace(inaxes=ax, button=1, xdata=55.0, ydata=30.0, x=420.0, y=50.0))
        self.assertEqual(len(win.saved_intervals), 2)
        self.assertEqual(win.saved_intervals[1].color, color2)
        self.assertNotIn(win.active_interval_color, (saved1.color, color2))
        self.assertEqual(len(win.plot_engine._interval_artists), 9)  # 3 intervalles visibles

        # Onglet Statistiques des voies : tableau des intervalles avec code couleur pour chaque jeu
        checked_count = sum(1 for v in win.curve_checked.values() if v)
        self.assertEqual(win.table_interval_stats.rowCount(), 3 * checked_count)
        col_labels = {
            win.table_interval_stats.item(r, 0).text()
            for r in range(win.table_interval_stats.rowCount())
        }
        self.assertIn("#1 Bleu", col_labels)
        self.assertIn("#2 Vert", col_labels)
        self.assertIn("#3 Ambre", col_labels)

        win.copy_all_intervals_to_clipboard()
        clip_all = QApplication.clipboard().text()
        self.assertIn("Couleur;Intervalle;Voie;Points;Moyenne;Min;Max;Pente;R²", clip_all)
        self.assertIn("#1 Bleu;", clip_all)
        self.assertIn("#2 Vert;", clip_all)
        self.assertIn("#3 Ambre;", clip_all)

        # Effacement complet
        win.clear_interval()
        self.assertEqual(len(win.saved_intervals), 0)
        self.assertIsNone(win.selected_interval)
        self.assertEqual(len(win.plot_engine._interval_artists), 0)
        self.assertEqual(win.table_interval_stats.rowCount(), 0)
        self.assertEqual(win.active_interval_color, "#2563EB")
        win.close()

    def test_hide_plot_title_and_text_annotation_optional_box(self) -> None:
        sample = Path(__file__).parent / "exemple_mesures.csv"
        win = MainWindow(initial_csv=sample)
        win.canvas.draw()

        # 1) Masquer le titre du graphique
        self.assertTrue(win.chk_show_title.isChecked())
        self.assertTrue(bool(win.plot_engine.axes.get_title()))

        win.chk_show_title.setChecked(False)
        win._update_presentation_only()
        self.assertFalse(win.edit_title.isEnabled())
        self.assertEqual(win.plot_engine.axes.get_title(), "")

        # Ré-affichage du titre
        win.chk_show_title.setChecked(True)
        win.edit_title.setText("Essai validé")
        win._update_presentation_only()
        self.assertTrue(win.edit_title.isEnabled())
        self.assertEqual(win.plot_engine.axes.get_title(), "Essai validé")

        # 2) Zone de texte sans entourage (show_box=False) puis avec entourage (show_box=True)
        win.add_text_annotation(15.0, 40.0, "Texte libre sans cadre", show_box=False)
        self.assertEqual(len(win.plot_engine._text_artist_pairs), 1)
        _, ann_no_box = win.plot_engine._text_artist_pairs[0]
        self.assertIsNone(ann_no_box.get_bbox_patch())

        win._set_text_annotation_box(0, True)
        _, ann_with_box = win.plot_engine._text_artist_pairs[0]
        self.assertIsNotNone(ann_with_box.get_bbox_patch())
        win.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
