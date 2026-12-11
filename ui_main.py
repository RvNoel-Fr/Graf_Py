"""Interface graphique principale de Graf_Py (PySide6 + Matplotlib)."""

from __future__ import annotations

from dataclasses import replace
import math
from pathlib import Path
from typing import Optional

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QColor, QCursor, QDragEnterEvent, QDropEvent, QIcon, QKeyEvent, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFontDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from analysis import (
    TREND_SCOPE_LABELS,
    TREND_TYPE_LABELS,
    IntervalCurveResult,
    TrendScope,
    TrendType,
    TrendlineResult,
    TrendlineSpec,
    compute_descriptive_stats,
    compute_interval_stats,
    compute_trendline,
    format_interval_report,
    format_trendline_report,
)
from csv_loader import (
    CsvDataset,
    assign_axes_by_unit,
    assign_colors_by_axis,
    compute_x_series,
    extract_unit,
    guess_x_column,
    load_csv,
)
from plot_engine import (
    INTERVAL_PALETTE,
    ArrowAnnotation,
    CurveConfig,
    HorizontalLineAnnotation,
    PlotEngine,
    PlotSettings,
    SavedInterval,
    TextAnnotation,
    VerticalLineAnnotation,
)
from styles import DARK_QSS, LIGHT_QSS


class IntervalResultsDialog(QDialog):
    """Fenêtre pop-up non modale affichant les statistiques sur l'intervalle."""

    def __init__(self, parent: MainWindow) -> None:
        super().__init__(parent)
        self.setWindowTitle("Analyse sur l'intervalle sélectionné")
        self.resize(760, 310)
        self.setMinimumSize(520, 220)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        hdr = QHBoxLayout()
        title_lbl = QLabel("Résultats de l'intervalle")
        title_lbl.setProperty("class", "SectionTitle")
        hdr.addWidget(title_lbl)

        self.lbl_interval_badge = QLabel("")
        self.lbl_interval_badge.setProperty("class", "MutedLabel")
        hdr.addWidget(self.lbl_interval_badge, 1)
        layout.addLayout(hdr)

        self.txt_interval_results = QPlainTextEdit()
        self.txt_interval_results.setReadOnly(True)
        layout.addWidget(self.txt_interval_results, 1)

        keep_row = QHBoxLayout()
        keep_row.setSpacing(10)
        self.chk_keep_intervals = QCheckBox(
            "Conserver automatiquement les intervalles (chaque Ctrl + Glisser utilise une nouvelle couleur)"
        )
        keep_row.addWidget(self.chk_keep_intervals, 1)
        self.lbl_saved_count = QLabel("")
        self.lbl_saved_count.setProperty("class", "MutedLabel")
        keep_row.addWidget(self.lbl_saved_count)
        layout.addLayout(keep_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_keep_interval = QPushButton("Conserver ce tracé")
        self.btn_keep_interval.setObjectName("PrimaryBtn")
        self.btn_keep_interval.setToolTip(
            "Conserve cet intervalle sur le graphique ; le prochain Ctrl + Glisser utilisera une autre couleur"
        )
        self.btn_copy_interval = QPushButton("Copier dans le presse-papiers")
        self.btn_copy_interval.setObjectName("ExportBtn")
        self.btn_clear_interval = QPushButton("Effacer les intervalles")
        self.btn_close = QPushButton("Fermer")

        btn_row.addWidget(self.btn_keep_interval)
        btn_row.addWidget(self.btn_copy_interval)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_clear_interval)
        btn_row.addWidget(self.btn_close)
        layout.addLayout(btn_row)

        self.btn_keep_interval.clicked.connect(lambda _=False: parent.keep_current_interval())
        self.btn_copy_interval.clicked.connect(lambda _=False: parent.copy_interval_to_clipboard())
        self.btn_clear_interval.clicked.connect(lambda _=False: parent.clear_interval())
        self.btn_close.clicked.connect(self.hide)


class TrendlinesDialog(QDialog):
    """Fenêtre non modale de gestion des courbes de tendance, équations et R²."""

    def __init__(self, parent: MainWindow) -> None:
        super().__init__(parent)
        self._main = parent
        self.setWindowTitle("Courbes de tendance — Équations & R²")
        self.resize(840, 440)
        self.setMinimumSize(640, 320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        # Barre d'ajout rapide d'une courbe de tendance
        add_card = QFrame()
        add_card.setProperty("class", "Card")
        add_layout = QVBoxLayout(add_card)
        add_layout.setContentsMargins(12, 10, 12, 10)
        add_layout.setSpacing(8)

        lbl_add = QLabel("Ajouter une courbe de tendance")
        lbl_add.setProperty("class", "SectionTitle")
        add_layout.addWidget(lbl_add)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        row1.addWidget(QLabel("Voie :"))
        self.combo_channel = QComboBox()
        row1.addWidget(self.combo_channel, 2)

        row1.addWidget(QLabel("Modèle :"))
        self.combo_type = QComboBox()
        self.combo_type.addItem("Linéaire (y = a·x + b)", "linear")
        self.combo_type.addItem("Polynomiale", "polynomial")
        self.combo_type.addItem("Exponentielle (y = a·e^(b·x))", "exponential")
        self.combo_type.addItem("Constante de temps τ (1er ordre)", "time_constant")
        self.combo_type.addItem("Moyenne mobile", "moving_average")
        row1.addWidget(self.combo_type, 2)

        self.lbl_param = QLabel("Degré :")
        row1.addWidget(self.lbl_param)
        self.spin_degree = QSpinBox()
        self.spin_degree.setRange(2, 6)
        self.spin_degree.setValue(2)
        row1.addWidget(self.spin_degree)

        self.spin_window = QSpinBox()
        self.spin_window.setRange(2, 500)
        self.spin_window.setValue(5)
        self.spin_window.setSuffix(" pts")
        row1.addWidget(self.spin_window)

        self.btn_add = QPushButton("Ajouter")
        self.btn_add.setObjectName("PrimaryBtn")
        row1.addWidget(self.btn_add)
        add_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(10)
        row2.addWidget(QLabel("Portée :"))
        self.combo_scope = QComboBox()
        self.combo_scope.addItem("Courbe complète", "full")
        self.combo_scope.addItem("Zone zoomée visible", "visible")
        self.combo_scope.addItem("Intervalle sélectionné", "interval")
        row2.addWidget(self.combo_scope)
        row2.addStretch(1)

        self.chk_show_eq_box = QCheckBox("Afficher l'encadré Équation & R² sur le graphique")
        self.chk_show_eq_box.setChecked(True)
        row2.addWidget(self.chk_show_eq_box)
        add_layout.addLayout(row2)

        layout.addWidget(add_card)

        # Tableau des courbes de tendance actives
        self.table_trends = QTableWidget(0, 6)
        self.table_trends.setHorizontalHeaderLabels(["Voie", "Modèle", "Équation", "R²", "Points", "Portée"])
        self.table_trends.setAlternatingRowColors(True)
        self.table_trends.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_trends.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table_trends.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_trends.verticalHeader().setVisible(False)
        hdr = self.table_trends.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table_trends, 1)

        # Boutons d'action
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_copy = QPushButton("Copier (tableur ;)")
        self.btn_copy.setObjectName("ExportBtn")
        self.btn_remove = QPushButton("Supprimer la sélection")
        self.btn_clear = QPushButton("Tout effacer")
        self.btn_close = QPushButton("Fermer")

        btn_row.addWidget(self.btn_copy)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_remove)
        btn_row.addWidget(self.btn_clear)
        btn_row.addWidget(self.btn_close)
        layout.addLayout(btn_row)

        self.combo_type.currentIndexChanged.connect(self._sync_param_widgets)
        self.btn_add.clicked.connect(self._on_add_clicked)
        self.chk_show_eq_box.toggled.connect(self._main.set_show_trendline_equations)
        self.btn_copy.clicked.connect(lambda _=False: self._main.copy_trendlines_to_clipboard())
        self.btn_remove.clicked.connect(self._on_remove_clicked)
        self.btn_clear.clicked.connect(lambda _=False: self._main.clear_trendlines())
        self.btn_close.clicked.connect(self.hide)
        self._sync_param_widgets()

    def _sync_param_widgets(self) -> None:
        t_type = self.combo_type.currentData()
        is_poly = t_type == "polynomial"
        is_ma = t_type == "moving_average"
        self.lbl_param.setVisible(is_poly or is_ma)
        self.spin_degree.setVisible(is_poly)
        self.spin_window.setVisible(is_ma)
        if is_poly:
            self.lbl_param.setText("Degré :")
        elif is_ma:
            self.lbl_param.setText("Fenêtre :")

    def _on_add_clicked(self) -> None:
        ch_name = self.combo_channel.currentData()
        t_type = self.combo_type.currentData()
        scope: TrendScope = self.combo_scope.currentData() or "full"
        if not ch_name or not t_type:
            return
        self._main.add_trendline(
            channel_name=ch_name,
            trend_type=t_type,
            degree=self.spin_degree.value(),
            window=self.spin_window.value(),
            scope=scope,
        )

    def _on_remove_clicked(self) -> None:
        row = self.table_trends.currentRow()
        if row >= 0:
            self._main.remove_trendline(row)

    def select_channel(self, channel_name: str) -> None:
        idx = self.combo_channel.findData(channel_name)
        if idx >= 0:
            self.combo_channel.setCurrentIndex(idx)

    def refresh(
        self,
        channels: list[str],
        results: list[TrendlineResult],
        has_interval: bool,
        show_equations: bool,
    ) -> None:
        prev_ch = self.combo_channel.currentData()
        self.combo_channel.blockSignals(True)
        self.combo_channel.clear()
        for ch_entry in channels:
            if isinstance(ch_entry, tuple):
                raw_name, disp_name = ch_entry
            else:
                raw_name = disp_name = ch_entry
            self.combo_channel.addItem(disp_name, raw_name)
        if prev_ch:
            idx = self.combo_channel.findData(prev_ch)
            if idx >= 0:
                self.combo_channel.setCurrentIndex(idx)
        self.combo_channel.blockSignals(False)

        self.btn_add.setEnabled(bool(channels))
        interval_idx = self.combo_scope.findData("interval")
        if interval_idx >= 0:
            model = self.combo_scope.model()
            if hasattr(model, "item"):
                item = model.item(interval_idx)
                if item is not None:
                    item.setEnabled(has_interval)
            if not has_interval and self.combo_scope.currentData() == "interval":
                self.combo_scope.setCurrentIndex(0)

        self.chk_show_eq_box.blockSignals(True)
        self.chk_show_eq_box.setChecked(show_equations)
        self.chk_show_eq_box.blockSignals(False)

        self.table_trends.setRowCount(0)
        for row_idx, tr in enumerate(results):
            self.table_trends.insertRow(row_idx)
            type_lbl = TREND_TYPE_LABELS.get(tr.trend_type, tr.trend_type)
            if tr.trend_type == "polynomial":
                type_lbl = f"Polynomiale (deg. {tr.degree})"
            elif tr.trend_type == "moving_average":
                type_lbl = f"Moy. mobile (n={tr.window})"
            r2_str = f"{tr.r_squared:.4f}" if tr.r_squared is not None else "N/D"
            scope = TREND_SCOPE_LABELS.get(tr.scope, "Intervalle" if tr.use_interval else "Complète")

            vals = [tr.channel_name, type_lbl, tr.equation_label, r2_str, str(tr.point_count), scope]
            for col_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if col_idx in (3, 4):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table_trends.setItem(row_idx, col_idx, item)

        has_rows = len(results) > 0
        self.btn_copy.setEnabled(has_rows)
        self.btn_remove.setEnabled(has_rows)
        self.btn_clear.setEnabled(has_rows)


class GrafNavigationToolbar(NavigationToolbar2QT):
    """Barre d'outils Matplotlib garantissant que 'Home' réinitialise X et tous les axes Y."""

    def __init__(self, canvas: FigureCanvasQTAgg, main_window: MainWindow) -> None:
        super().__init__(canvas, main_window)
        self._main = main_window

    def home(self, *args) -> None:  # type: ignore[override]
        if not self._main.reset_axes_view():
            super().home(*args)


class MainWindow(QMainWindow):
    """Fenêtre principale de visualisation de courbes CSV."""

    def __init__(self, initial_csv: Optional[Path] = None) -> None:
        super().__init__()
        self.setWindowTitle("Graf_Py — Visualiseur & Exportateur de Courbes CSV")
        self.resize(1380, 860)
        self.setMinimumSize(1080, 680)
        self.setAcceptDrops(True)

        self.dataset: Optional[CsvDataset] = None
        self.curve_colors: dict[str, str] = {}
        self.curve_checked: dict[str, bool] = {}
        self.curve_units: dict[str, str] = {}
        self.curve_axes: dict[str, str] = {}
        self.curve_display_names: dict[str, str] = {}
        self.manual_color_channels: set[str] = set()
        self.dark_ui = False
        self._updating_table = False
        self.selected_interval: Optional[tuple[float, float]] = None
        self.saved_intervals: list[SavedInterval] = []
        self.active_interval_color: str = INTERVAL_PALETTE[0]
        self._is_selecting_interval = False
        self._interval_anchor_x: float = 0.0
        self.legend_loc: str = "best"
        self.legend_manual_xy: Optional[tuple[float, float]] = None
        self.legend_font_size: float = 9.0
        self.legend_font_color: Optional[str] = None
        self.axis_font_family: Optional[str] = None
        self.axis_label_size: Optional[float] = None
        self.axis_tick_size: Optional[float] = None
        self.vlines: list[VerticalLineAnnotation] = []
        self.hlines: list[HorizontalLineAnnotation] = []
        self.text_annotations: list[TextAnnotation] = []
        self.arrows: list[ArrowAnnotation] = []
        self.selected_annotation: Optional[tuple[str, int]] = None
        self.selected_curve: Optional[str] = None
        self._drag_ann_state: Optional[dict] = None
        self._arrow_mode: Optional[str] = None  # None | 'waiting_start' | 'dragging' | 'waiting_end'
        self._arrow_axis_key: str = "y1"
        self._arrow_press_px: tuple[float, float] = (0.0, 0.0)
        self._preview_arrow: Optional[ArrowAnnotation] = None
        self._last_auto_limits: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {}
        self.trendline_specs: list[TrendlineSpec] = []
        self.trendline_results: list[TrendlineResult] = []
        self.show_trendline_equations: bool = True

        self.plot_engine = PlotEngine()
        self.canvas = FigureCanvasQTAgg(self.plot_engine.figure)
        self.toolbar = GrafNavigationToolbar(self.canvas, self)

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(80)
        self._render_timer.timeout.connect(self._render_plot)

        self._presentation_timer = QTimer(self)
        self._presentation_timer.setSingleShot(True)
        self._presentation_timer.setInterval(60)
        self._presentation_timer.timeout.connect(self._update_presentation_only)

        self._build_ui()
        self.interval_dialog = IntervalResultsDialog(self)
        self.trendlines_dialog = TrendlinesDialog(self)
        self._apply_ui_theme(dark=False)
        self._connect_signals()
        self._render_plot()

        if initial_csv and initial_csv.exists():
            self.load_file(initial_csv)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Barre supérieure ---
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(16, 10, 16, 10)
        top_layout.setSpacing(10)

        brand_box = QVBoxLayout()
        brand_box.setSpacing(1)
        title_lbl = QLabel("Graf_Py")
        title_lbl.setObjectName("AppTitle")
        sub_lbl = QLabel("Visualisation multi-voies CSV & Exports haute résolution")
        sub_lbl.setObjectName("AppSubtitle")
        brand_box.addWidget(title_lbl)
        brand_box.addWidget(sub_lbl)
        top_layout.addLayout(brand_box)

        top_layout.addStretch(1)

        self.btn_open = QPushButton("Ouvrir un CSV...")
        self.btn_open.setObjectName("PrimaryBtn")
        top_layout.addWidget(self.btn_open)

        top_layout.addWidget(QLabel("Résolution :"))
        self.combo_dpi = QComboBox()
        self.combo_dpi.addItems(["150 DPI", "300 DPI", "600 DPI", "1200 DPI"])
        self.combo_dpi.setCurrentText("300 DPI")
        self.combo_dpi.setToolTip("Résolution utilisée pour les exports PNG et JPG")
        top_layout.addWidget(self.combo_dpi)

        self.btn_export_png = QPushButton("Exporter PNG")
        self.btn_export_png.setObjectName("ExportBtn")
        self.btn_export_jpg = QPushButton("Exporter JPG")
        self.btn_export_jpg.setObjectName("ExportBtn")
        self.btn_export_svg = QPushButton("Exporter SVG")
        self.btn_export_svg.setObjectName("ExportBtn")

        for btn in (self.btn_export_png, self.btn_export_jpg, self.btn_export_svg):
            btn.setEnabled(False)
            top_layout.addWidget(btn)

        self.btn_toggle_ui_theme = QPushButton("Mode sombre")
        self.btn_toggle_ui_theme.setCheckable(True)
        top_layout.addWidget(self.btn_toggle_ui_theme)

        root_layout.addWidget(top_bar)

        # --- Corps principal (Splitter gauche / droite) ---
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setContentsMargins(12, 12, 12, 12)
        splitter.setHandleWidth(6)

        left_panel = self._build_left_panel()
        right_panel = self._build_right_panel()

        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([540, 840])

        root_layout.addWidget(splitter, 1)

        # --- Barre d'état ---
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.coord_label = QLabel("Curseur : —")
        self.status_bar.addPermanentWidget(self.coord_label)
        self.status_bar.showMessage("Glissez-déposez un fichier CSV ou cliquez sur « Ouvrir un CSV... »")

    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(10)

        # 1) Carte Fichier & Format CSV + Axe X
        file_card = QFrame()
        file_card.setProperty("class", "Card")
        file_layout = QVBoxLayout(file_card)
        file_layout.setContentsMargins(12, 10, 12, 10)
        file_layout.setSpacing(8)

        lbl_file_hdr = QLabel("Source CSV & Axe des abscisses")
        lbl_file_hdr.setProperty("class", "SectionTitle")
        file_layout.addWidget(lbl_file_hdr)

        self.lbl_file_info = QLabel("Aucun fichier chargé")
        self.lbl_file_info.setProperty("class", "MutedLabel")
        self.lbl_file_info.setWordWrap(True)
        file_layout.addWidget(self.lbl_file_info)

        csv_opts_row = QHBoxLayout()
        csv_opts_row.setSpacing(6)
        csv_opts_row.addWidget(QLabel("Séparateur :"))
        self.combo_sep = QComboBox()
        self.combo_sep.addItem("Auto", None)
        self.combo_sep.addItem("Point-virgule (;)", ";")
        self.combo_sep.addItem("Virgule (,)", ",")
        self.combo_sep.addItem("Tabulation", "\t")
        csv_opts_row.addWidget(self.combo_sep, 1)

        csv_opts_row.addWidget(QLabel("Décimale :"))
        self.combo_dec = QComboBox()
        self.combo_dec.addItem("Auto", None)
        self.combo_dec.addItem("Point (.)", ".")
        self.combo_dec.addItem("Virgule (,)", ",")
        csv_opts_row.addWidget(self.combo_dec, 1)
        file_layout.addLayout(csv_opts_row)

        x_row = QHBoxLayout()
        x_row.addWidget(QLabel("Axe X :"))
        self.combo_x_axis = QComboBox()
        self.combo_x_axis.addItem("Index d'échantillon (0, 1, 2...)", None)
        x_row.addWidget(self.combo_x_axis, 1)
        file_layout.addLayout(x_row)

        pdt_row = QHBoxLayout()
        pdt_row.setSpacing(6)
        pdt_row.addWidget(QLabel("1 pdt :"))
        self.spin_pdt_seconds = QDoubleSpinBox()
        self.spin_pdt_seconds.setRange(0.0, 86400.0)
        self.spin_pdt_seconds.setDecimals(2)
        self.spin_pdt_seconds.setSingleStep(1.0)
        self.spin_pdt_seconds.setSpecialValueText("Auto")
        self.spin_pdt_seconds.setSuffix(" s")
        self.spin_pdt_seconds.setToolTip("Intervalle en secondes entre 2 mesures (extrait automatiquement de '(1 pdt=xx s)')")
        pdt_row.addWidget(self.spin_pdt_seconds)

        self.chk_x_hours = QCheckBox("Tracer X en heures : Temps (heure)")
        self.chk_x_hours.setToolTip("Convertit l'axe des abscisses en heures avec le libellé 'Temps (heure)'")
        pdt_row.addWidget(self.chk_x_hours, 1)
        file_layout.addLayout(pdt_row)

        layout.addWidget(file_card)

        # 2) Carte Tableau de cases à cocher des voies
        channels_card = QFrame()
        channels_card.setProperty("class", "Card")
        ch_layout = QVBoxLayout(channels_card)
        ch_layout.setContentsMargins(12, 10, 12, 10)
        ch_layout.setSpacing(8)

        hdr_row = QHBoxLayout()
        lbl_ch_hdr = QLabel("Voies détectées (colonnes)")
        lbl_ch_hdr.setProperty("class", "SectionTitle")
        hdr_row.addWidget(lbl_ch_hdr)
        hdr_row.addStretch(1)
        self.btn_auto_axes = QPushButton("Auto-axes")
        self.btn_auto_axes.setToolTip("Réaffecter automatiquement y1, y2, y3... selon les unités des voies")
        hdr_row.addWidget(self.btn_auto_axes)
        self.lbl_selected_count = QLabel("0 / 0 cochée(s)")
        self.lbl_selected_count.setProperty("class", "MutedLabel")
        hdr_row.addWidget(self.lbl_selected_count)
        ch_layout.addLayout(hdr_row)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("Filtrer les voies...")
        self.edit_search.setClearButtonEnabled(True)
        filter_row.addWidget(self.edit_search, 1)

        self.btn_select_all = QPushButton("Tout")
        self.btn_select_none = QPushButton("Aucun")
        self.btn_invert = QPushButton("Inverser")
        for b in (self.btn_select_all, self.btn_select_none, self.btn_invert):
            b.setMinimumWidth(62)
            filter_row.addWidget(b)
        ch_layout.addLayout(filter_row)

        self.table_channels = QTableWidget(0, 6)
        self.table_channels.setHorizontalHeaderLabels(
            ["✓", "Col", "Nom de la voie", "Unité", "Axe", "Plage"]
        )
        self.table_channels.setAlternatingRowColors(True)
        self.table_channels.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_channels.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        self.table_channels.verticalHeader().setVisible(False)
        self.table_channels.verticalHeader().setDefaultSectionSize(30)

        header = self.table_channels.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self.table_channels.setColumnWidth(0, 34)
        self.table_channels.setColumnWidth(1, 38)
        self.table_channels.setColumnWidth(3, 54)
        self.table_channels.setColumnWidth(4, 54)
        self.table_channels.setColumnWidth(5, 108)

        ch_layout.addWidget(self.table_channels, 1)
        layout.addWidget(channels_card, 1)

        # 3) Carte Options de présentation du graphique
        style_card = QFrame()
        style_card.setProperty("class", "Card")
        style_layout = QVBoxLayout(style_card)
        style_layout.setContentsMargins(12, 10, 12, 10)
        style_layout.setSpacing(6)

        lbl_style_hdr = QLabel("Présentation du graphique")
        lbl_style_hdr.setProperty("class", "SectionTitle")
        style_layout.addWidget(lbl_style_hdr)

        form = QFormLayout()
        form.setSpacing(6)
        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        self.edit_title = QLineEdit()
        self.edit_title.setPlaceholderText("Titre du graphique (auto si vide)")
        self.chk_show_title = QCheckBox("Afficher")
        self.chk_show_title.setChecked(True)
        self.chk_show_title.setToolTip("Décocher pour ne pas afficher de titre au graphique")
        title_row.addWidget(self.edit_title, 1)
        title_row.addWidget(self.chk_show_title)
        self.edit_xlabel = QLineEdit()
        self.edit_xlabel.setPlaceholderText("Libellé axe X (auto si vide)")
        self.edit_ylabel = QLineEdit("Valeurs")
        form.addRow("Titre :", title_row)
        form.addRow("Axe X :", self.edit_xlabel)
        form.addRow("Axe Y :", self.edit_ylabel)

        self.combo_plot_theme = QComboBox()
        self.combo_plot_theme.addItems(["Clair Moderne", "Publication Scientifique", "Sombre Élégant"])
        form.addRow("Style :", self.combo_plot_theme)

        mode_row = QHBoxLayout()
        self.combo_line_mode = QComboBox()
        self.combo_line_mode.addItems(["Lignes", "Points", "Lignes + Points"])
        self.spin_width = QDoubleSpinBox()
        self.spin_width.setRange(0.5, 6.0)
        self.spin_width.setSingleStep(0.5)
        self.spin_width.setValue(1.0)
        self.spin_width.setSuffix(" px")
        mode_row.addWidget(self.combo_line_mode, 2)
        mode_row.addWidget(self.spin_width, 1)
        form.addRow("Tracé :", mode_row)
        style_layout.addLayout(form)

        checks_row = QHBoxLayout()
        self.chk_grid = QCheckBox("Grille")
        self.chk_grid.setChecked(True)
        self.chk_legend = QCheckBox("Légende")
        self.chk_legend.setChecked(True)
        checks_row.addWidget(self.chk_grid)
        checks_row.addWidget(self.chk_legend)
        checks_row.addStretch(1)
        style_layout.addLayout(checks_row)

        layout.addWidget(style_card)
        return panel

    def _build_right_panel(self) -> QWidget:
        tabs = QTabWidget()

        # Onglet 1 : Graphique interactif (pleine hauteur, résultats en pop-up)
        graph_tab = QWidget()
        graph_layout = QVBoxLayout(graph_tab)
        graph_layout.setContentsMargins(10, 10, 10, 10)
        graph_layout.setSpacing(6)

        toolbar_row = QHBoxLayout()
        toolbar_row.setSpacing(8)
        toolbar_row.addWidget(self.toolbar, 1)

        self.btn_interval_mode = QPushButton("Sélection intervalle (Ctrl+Glisser)")
        self.btn_interval_mode.setCheckable(True)
        self.btn_interval_mode.setToolTip(
            "Activez ce bouton pour sélectionner un intervalle à la souris sans maintenir Ctrl, "
            "ou maintenez simplement Ctrl + clic gauche + glisser à tout moment."
        )
        toolbar_row.addWidget(self.btn_interval_mode)

        self.btn_show_interval_popup = QPushButton("Résultats intervalle")
        self.btn_show_interval_popup.setEnabled(False)
        self.btn_show_interval_popup.setToolTip("Afficher la fenêtre des statistiques de l'intervalle sélectionné")
        toolbar_row.addWidget(self.btn_show_interval_popup)

        self.btn_clear_interval = QPushButton("Effacer intervalle")
        self.btn_clear_interval.setEnabled(False)
        toolbar_row.addWidget(self.btn_clear_interval)

        self.btn_trendlines = QPushButton("Tendances")
        self.btn_trendlines.setToolTip(
            "Ajouter et gérer les courbes de tendance (linéaire, polynomiale, exponentielle, moyenne mobile) avec équation et R²"
        )
        toolbar_row.addWidget(self.btn_trendlines)
        graph_layout.addLayout(toolbar_row)

        graph_layout.addWidget(self.canvas, 1)
        tabs.addTab(graph_tab, "Graphique interactif")

        # Onglet 2 : Résumé statistique (global + par intervalle sélectionné)
        stats_tab = QWidget()
        stats_layout = QVBoxLayout(stats_tab)
        stats_layout.setContentsMargins(12, 12, 12, 12)
        stats_layout.setSpacing(8)

        stats_note = QLabel("Statistiques descriptives globales des voies cochées :")
        stats_note.setProperty("class", "SectionTitle")
        stats_layout.addWidget(stats_note)

        self.table_stats = QTableWidget(0, 8)
        self.table_stats.setHorizontalHeaderLabels(
            ["Voie", "Points", "Minimum", "Maximum", "Moyenne", "Médiane", "Écart-type", "Q25 / Q75"]
        )
        self.table_stats.setAlternatingRowColors(True)
        self.table_stats.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_stats.verticalHeader().setVisible(False)
        stats_hdr = self.table_stats.horizontalHeader()
        stats_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col_idx in range(1, 8):
            stats_hdr.setSectionResizeMode(col_idx, QHeaderView.ResizeMode.ResizeToContents)
        stats_layout.addWidget(self.table_stats, 1)

        int_hdr_row = QHBoxLayout()
        lbl_int_stats = QLabel("Statistiques par intervalle sélectionné (avec code couleur)")
        lbl_int_stats.setProperty("class", "SectionTitle")
        int_hdr_row.addWidget(lbl_int_stats)
        int_hdr_row.addStretch(1)
        self.btn_copy_all_intervals = QPushButton("Copier tous les intervalles (tableur ;)")
        self.btn_copy_all_intervals.setObjectName("ExportBtn")
        self.btn_copy_all_intervals.setEnabled(False)
        int_hdr_row.addWidget(self.btn_copy_all_intervals)
        stats_layout.addLayout(int_hdr_row)

        self.table_interval_stats = QTableWidget(0, 9)
        self.table_interval_stats.setHorizontalHeaderLabels(
            ["Couleur", "Intervalle", "Voie", "Points", "Moyenne", "Min", "Max", "Pente", "R²"]
        )
        self.table_interval_stats.setAlternatingRowColors(True)
        self.table_interval_stats.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_interval_stats.verticalHeader().setVisible(False)
        int_hdr = self.table_interval_stats.horizontalHeader()
        int_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        int_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        int_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for col_idx in range(3, 9):
            int_hdr.setSectionResizeMode(col_idx, QHeaderView.ResizeMode.ResizeToContents)
        stats_layout.addWidget(self.table_interval_stats, 1)

        tabs.addTab(stats_tab, "Statistiques des voies")
        return tabs

    def _connect_signals(self) -> None:
        self.btn_open.clicked.connect(self._on_open_dialog)
        self.btn_export_png.clicked.connect(lambda: self._on_export("png"))
        self.btn_export_jpg.clicked.connect(lambda: self._on_export("jpg"))
        self.btn_export_svg.clicked.connect(lambda: self._on_export("svg"))
        self.btn_toggle_ui_theme.toggled.connect(self._on_toggle_ui_theme)

        self.combo_sep.currentIndexChanged.connect(self._reload_current_file)
        self.combo_dec.currentIndexChanged.connect(self._reload_current_file)
        self.combo_x_axis.currentIndexChanged.connect(self._on_x_axis_changed)
        self.spin_pdt_seconds.valueChanged.connect(lambda _val: self._on_pdt_or_hours_changed())
        self.chk_x_hours.toggled.connect(lambda _checked: self._on_pdt_or_hours_changed())

        self.btn_interval_mode.toggled.connect(self._on_interval_mode_toggled)
        self.btn_show_interval_popup.clicked.connect(lambda _=False: self._show_interval_popup())
        self.btn_clear_interval.clicked.connect(lambda _=False: self.clear_interval())
        self.btn_trendlines.clicked.connect(lambda _=False: self._show_trendlines_dialog())
        self.btn_copy_all_intervals.clicked.connect(lambda _=False: self.copy_all_intervals_to_clipboard())

        self.edit_search.textChanged.connect(self._filter_channel_rows)
        self.btn_auto_axes.clicked.connect(lambda _=False: self._reassign_axes_from_units())
        self.btn_select_all.clicked.connect(lambda: self._set_all_visible_checked(True))
        self.btn_select_none.clicked.connect(lambda: self._set_all_visible_checked(False))
        self.btn_invert.clicked.connect(self._invert_visible_checked)
        self.table_channels.itemChanged.connect(self._on_channel_item_changed)

        self.edit_title.textChanged.connect(self._schedule_presentation_update)
        self.chk_show_title.toggled.connect(self._on_show_title_toggled)
        self.edit_xlabel.textChanged.connect(self._schedule_presentation_update)
        self.edit_ylabel.textChanged.connect(self._schedule_presentation_update)
        self.combo_plot_theme.currentIndexChanged.connect(self._schedule_presentation_update)
        self.combo_line_mode.currentIndexChanged.connect(self._schedule_presentation_update)
        self.spin_width.valueChanged.connect(self._schedule_presentation_update)
        self.chk_grid.toggled.connect(self._schedule_presentation_update)
        self.chk_legend.toggled.connect(lambda _checked: self._update_legend_only())

        self.canvas.mpl_connect("button_press_event", self._on_mouse_press)
        self.canvas.mpl_connect("motion_notify_event", self._on_mouse_move)
        self.canvas.mpl_connect("button_release_event", self._on_mouse_release)

    def _apply_ui_theme(self, dark: bool) -> None:
        self.dark_ui = dark
        self.setStyleSheet(DARK_QSS if dark else LIGHT_QSS)
        self.btn_toggle_ui_theme.setText("Mode clair" if dark else "Mode sombre")

    def _on_toggle_ui_theme(self, checked: bool) -> None:
        self._apply_ui_theme(checked)
        if checked and self.combo_plot_theme.currentText() == "Clair Moderne":
            self.combo_plot_theme.setCurrentText("Sombre Élégant")
        elif not checked and self.combo_plot_theme.currentText() == "Sombre Élégant":
            self.combo_plot_theme.setCurrentText("Clair Moderne")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith((".csv", ".txt", ".tsv")):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        for url in event.mimeData().urls():
            local = Path(url.toLocalFile())
            if local.is_file():
                self.load_file(local)
                break

    def _on_open_dialog(self) -> None:
        start_dir = str(self.dataset.file_path.parent) if self.dataset else str(Path.cwd())
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Ouvrir un fichier CSV",
            start_dir,
            "Fichiers CSV (*.csv *.txt *.tsv);;Tous les fichiers (*.*)",
        )
        if file_path:
            self.load_file(Path(file_path))

    def _reload_current_file(self) -> None:
        if self.dataset is not None:
            self.load_file(self.dataset.file_path)

    def load_file(self, path: Path) -> None:
        """Charge le fichier CSV sélectionné et met à jour le tableau des voies."""
        sep = self.combo_sep.currentData()
        dec = self.combo_dec.currentData()
        try:
            dataset = load_csv(path, delimiter=sep, decimal=dec)
        except Exception as exc:
            QMessageBox.critical(self, "Erreur de lecture CSV", f"Impossible de lire le fichier :\n{exc}")
            return

        self.dataset = dataset
        self.curve_colors = {ch.name: ch.default_color for ch in dataset.channels}
        self.curve_units = {ch.name: ch.unit for ch in dataset.channels}
        self.curve_axes = {ch.name: ch.default_y_axis for ch in dataset.channels}
        self.curve_display_names = {ch.name: ch.name for ch in dataset.channels}
        self.manual_color_channels.clear()
        self.curve_checked = {}
        self.vlines.clear()
        self.hlines.clear()
        self.text_annotations.clear()
        self.arrows.clear()
        self.selected_annotation = None
        self.selected_curve = None
        self._drag_ann_state = None
        self._last_auto_limits.clear()
        self.trendline_specs.clear()
        self.trendline_results.clear()
        self._cancel_arrow_mode(update_plot=False)
        self.clear_interval(re_render=False)

        # Par défaut : la 1ère colonne de type pas de temps / temps / date sert d'axe X,
        # et on pré-coche jusqu'à 3 voies numériques traçables pour afficher un premier tracé immédiat.
        default_x_col = "__pdt_seconds__" if dataset.time_step_seconds is not None else guess_x_column(dataset.channels)
        auto_checked = 0
        for ch in dataset.channels:
            if not ch.is_time_step and ch.name != default_x_col and ch.is_numeric and ch.valid_count > 0 and auto_checked < 3:
                self.curve_checked[ch.name] = True
                auto_checked += 1
            else:
                self.curve_checked[ch.name] = False

        self.spin_pdt_seconds.blockSignals(True)
        self.spin_pdt_seconds.setValue(dataset.time_step_seconds or 0.0)
        self.spin_pdt_seconds.blockSignals(False)

        self._populate_x_combo(default_x_col)
        self._populate_channels_table()

        sep_display = "\\t" if dataset.delimiter == "\t" else dataset.delimiter
        pdt_info = f"  |  1 pdt = {dataset.time_step_seconds:g} s" if dataset.time_step_seconds is not None else ""
        self.lbl_file_info.setText(
            f"{dataset.file_path.name}  •  {dataset.row_count} lignes  •  {len(dataset.channels)} voies\n"
            f"Encodage : {dataset.encoding}  |  Séparateur : '{sep_display}'  |  Décimale : '{dataset.decimal}'{pdt_info}"
        )

        for btn in (self.btn_export_png, self.btn_export_jpg, self.btn_export_svg):
            btn.setEnabled(True)

        self.status_bar.showMessage(f"Fichier chargé : {dataset.file_path}")
        self._render_plot()

    @staticmethod
    def _guess_x_column(dataset: CsvDataset) -> Optional[str]:
        return guess_x_column(dataset.channels)

    def _populate_x_combo(self, selected_x: Optional[str]) -> None:
        self.combo_x_axis.blockSignals(True)
        self.combo_x_axis.clear()
        if self.dataset and self.dataset.time_step_seconds is not None:
            self.combo_x_axis.addItem(
                f"Temps calculé (1 pdt = {self.dataset.time_step_seconds:g} s)",
                "__pdt_seconds__",
            )
        self.combo_x_axis.addItem("Index d'échantillon (0, 1, 2...)", None)
        if self.dataset:
            for ch in self.dataset.channels:
                if ch.is_numeric or ch.is_datetime:
                    self.combo_x_axis.addItem(ch.name, ch.name)
        idx = self.combo_x_axis.findData(selected_x)
        self.combo_x_axis.setCurrentIndex(idx if idx >= 0 else 0)
        self.combo_x_axis.blockSignals(False)

    def _populate_channels_table(self) -> None:
        self._updating_table = True
        self.table_channels.setRowCount(0)
        if not self.dataset:
            self._updating_table = False
            self._update_selected_counter()
            return

        axis_options = [f"y{i}" for i in range(1, 11)]

        for row_idx, ch in enumerate(self.dataset.channels):
            self.table_channels.insertRow(row_idx)
            plot_eligible = ch.is_numeric and not ch.is_time_step

            # Col 0 : Case à cocher
            chk_item = QTableWidgetItem()
            if plot_eligible:
                chk_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                chk_item.setCheckState(Qt.CheckState.Checked if self.curve_checked.get(ch.name, False) else Qt.CheckState.Unchecked)
            else:
                chk_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                chk_item.setToolTip(
                    "Colonne pas de temps (non tracée en Y)" if ch.is_time_step else "Colonne non numérique"
                )
            chk_item.setData(Qt.ItemDataRole.UserRole, ch.name)
            self.table_channels.setItem(row_idx, 0, chk_item)

            # Col 1 : Pastille couleur cliquable
            if plot_eligible:
                color_btn = QPushButton()
                color_btn.setFixedSize(26, 20)
                color_hex = self.curve_colors.get(ch.name, ch.default_color)
                self._style_color_button(color_btn, color_hex)
                color_btn.setToolTip("Cliquer pour modifier la couleur de cette courbe")
                color_btn.clicked.connect(lambda _=False, name=ch.name, btn=color_btn: self._pick_curve_color(name, btn))
                self.table_channels.setCellWidget(row_idx, 1, color_btn)
            else:
                dash_item = QTableWidgetItem("—")
                dash_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                dash_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table_channels.setItem(row_idx, 1, dash_item)

            # Col 2 : Nom de la voie affiché sur le graphique (éditable par double-clic)
            disp_name = self._get_display_name(ch.name)
            name_item = QTableWidgetItem(disp_name)
            name_item.setData(Qt.ItemDataRole.UserRole, ch.name)
            if plot_eligible:
                name_item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable
                )
                name_item.setToolTip(
                    f"Colonne CSV : {ch.name}\nPoints valides : {ch.valid_count} / {ch.total_count}\n"
                    "Double-clic pour modifier le nom affiché sur le graphique"
                )
            else:
                name_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                name_item.setToolTip(f"{ch.name}\nPoints valides : {ch.valid_count} / {ch.total_count}")
                name_item.setForeground(QColor("#94A3B8"))
            self.table_channels.setItem(row_idx, 2, name_item)

            # Col 3 : Unité détectée (éditable par double-clic)
            unit_str = self.curve_units.get(ch.name, ch.unit)
            unit_item = QTableWidgetItem("pdt" if ch.is_time_step else unit_str)
            unit_item.setData(Qt.ItemDataRole.UserRole, ch.name)
            unit_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not plot_eligible:
                unit_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            else:
                unit_item.setToolTip("Unité extraite de l'entête (double-clic pour modifier)")
            self.table_channels.setItem(row_idx, 3, unit_item)

            # Col 4 : Axe vertical affecté (y1, y2, y3...)
            if plot_eligible:
                axis_combo = QComboBox()
                axis_combo.addItems(axis_options)
                assigned = self.curve_axes.get(ch.name, ch.default_y_axis)
                if assigned not in axis_options:
                    axis_combo.addItem(assigned)
                axis_combo.setCurrentText(assigned)
                axis_combo.setToolTip("Axe vertical utilisé pour cette voie")
                axis_combo.currentTextChanged.connect(
                    lambda val, name=ch.name: self._on_curve_axis_changed(name, val)
                )
                self.table_channels.setCellWidget(row_idx, 4, axis_combo)
            else:
                na_item = QTableWidgetItem("X" if ch.is_time_step else "—")
                na_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                na_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table_channels.setItem(row_idx, 4, na_item)

            # Col 5 : Plage Min / Max
            if ch.is_time_step and self.dataset.time_step_seconds is not None:
                range_str = f"1 pdt = {self.dataset.time_step_seconds:g} s"
            elif ch.is_numeric and ch.min_val is not None and ch.max_val is not None:
                range_str = f"[{ch.min_val:.4g} ; {ch.max_val:.4g}]"
            elif ch.is_datetime:
                range_str = "Horodatage"
            else:
                range_str = "Texte"
            range_item = QTableWidgetItem(range_str)
            range_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            range_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table_channels.setItem(row_idx, 5, range_item)

        self._updating_table = False
        self._filter_channel_rows()
        self._update_selected_counter()

    @staticmethod
    def _style_color_button(btn: QPushButton, hex_color: str) -> None:
        btn.setStyleSheet(
            f"background-color: {hex_color}; border: 1px solid #475569; border-radius: 4px; padding: 0px;"
        )

    def _pick_curve_color(self, channel_name: str, btn: QPushButton) -> None:
        current = QColor(self.curve_colors.get(channel_name, "#2563EB"))
        chosen = QColorDialog.getColor(current, self, f"Couleur — {channel_name}")
        if chosen.isValid():
            hex_color = chosen.name()
            self.curve_colors[channel_name] = hex_color
            self.manual_color_channels.add(channel_name)
            self._style_color_button(btn, hex_color)
            self._schedule_render()

    def _get_display_name(self, channel_name: str) -> str:
        return self.curve_display_names.get(channel_name, channel_name).strip() or channel_name

    def _filter_channel_rows(self) -> None:
        query = self.edit_search.text().strip().lower()
        for row in range(self.table_channels.rowCount()):
            name_item = self.table_channels.item(row, 2)
            if not query:
                visible = True
            elif name_item is not None:
                raw_name = str(name_item.data(Qt.ItemDataRole.UserRole) or "")
                visible = query in name_item.text().lower() or query in raw_name.lower()
            else:
                visible = False
            self.table_channels.setRowHidden(row, not visible)

    def _on_channel_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating_table:
            return
        ch_name = item.data(Qt.ItemDataRole.UserRole)
        if not ch_name:
            return
        if item.column() == 0:
            self.curve_checked[ch_name] = item.checkState() == Qt.CheckState.Checked
            self._update_selected_counter()
            self._schedule_render()
        elif item.column() == 2:
            new_label = item.text().strip()
            if not new_label:
                new_label = ch_name
                self._updating_table = True
                item.setText(new_label)
                self._updating_table = False
            self.curve_display_names[ch_name] = new_label
            self.trendline_results = self._compute_active_trendlines()
            self._update_presentation_only()
            self._refresh_stats_table()
            self._refresh_trendlines_ui()
            self._update_interval_results()
        elif item.column() == 3:
            self.curve_units[ch_name] = item.text().strip()
            self._schedule_render()

    def _on_curve_axis_changed(self, channel_name: str, axis_name: str) -> None:
        if self._updating_table:
            return
        self.curve_axes[channel_name] = axis_name
        self.manual_color_channels.discard(channel_name)
        self._sync_colors_with_axes()
        self._schedule_render()

    def _sync_colors_with_axes(self) -> None:
        """Met à jour les tons des courbes selon leur axe et rafraîchit les pastilles."""
        if not self.dataset:
            return
        x_col = self.combo_x_axis.currentData()
        new_colors = assign_colors_by_axis(self.dataset.channels, self.curve_axes, x_column=x_col)
        for ch in self.dataset.channels:
            if ch.name not in self.manual_color_channels:
                self.curve_colors[ch.name] = new_colors.get(ch.name, ch.default_color)

        for row_idx, ch in enumerate(self.dataset.channels):
            btn = self.table_channels.cellWidget(row_idx, 1)
            if isinstance(btn, QPushButton):
                self._style_color_button(btn, self.curve_colors.get(ch.name, ch.default_color))

    def _reassign_axes_from_units(self) -> None:
        if not self.dataset:
            return
        x_col = self.combo_x_axis.currentData()
        self.curve_axes = assign_axes_by_unit(
            self.dataset.channels,
            x_column=x_col,
            unit_overrides=self.curve_units,
        )
        self.manual_color_channels.clear()
        self._last_auto_limits.clear()
        new_colors = assign_colors_by_axis(self.dataset.channels, self.curve_axes, x_column=x_col)
        self.curve_colors.update(new_colors)
        self._populate_channels_table()
        self._render_plot()

    def _set_all_visible_checked(self, checked: bool) -> None:
        self._updating_table = True
        for row in range(self.table_channels.rowCount()):
            if self.table_channels.isRowHidden(row):
                continue
            item = self.table_channels.item(row, 0)
            if item and (item.flags() & Qt.ItemFlag.ItemIsUserCheckable):
                item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
                ch_name = item.data(Qt.ItemDataRole.UserRole)
                if ch_name:
                    self.curve_checked[ch_name] = checked
        self._updating_table = False
        self._update_selected_counter()
        self._schedule_render()

    def _invert_visible_checked(self) -> None:
        self._updating_table = True
        for row in range(self.table_channels.rowCount()):
            if self.table_channels.isRowHidden(row):
                continue
            item = self.table_channels.item(row, 0)
            if item and (item.flags() & Qt.ItemFlag.ItemIsUserCheckable):
                new_state = item.checkState() != Qt.CheckState.Checked
                item.setCheckState(Qt.CheckState.Checked if new_state else Qt.CheckState.Unchecked)
                ch_name = item.data(Qt.ItemDataRole.UserRole)
                if ch_name:
                    self.curve_checked[ch_name] = new_state
        self._updating_table = False
        self._update_selected_counter()
        self._schedule_render()

    def _update_selected_counter(self) -> None:
        if not self.dataset:
            self.lbl_selected_count.setText("0 / 0 cochée(s)")
            return
        numeric_total = sum(1 for ch in self.dataset.channels if ch.is_numeric and not ch.is_time_step)
        checked_count = sum(
            1
            for ch in self.dataset.channels
            if ch.is_numeric and not ch.is_time_step and self.curve_checked.get(ch.name, False)
        )
        self.lbl_selected_count.setText(f"{checked_count} / {numeric_total} cochée(s)")

    def _collect_settings(self) -> PlotSettings:
        curves: list[CurveConfig] = []
        if self.dataset:
            for ch in self.dataset.channels:
                curves.append(
                    CurveConfig(
                        name=ch.name,
                        color=self.curve_colors.get(ch.name, ch.default_color),
                        visible=self.curve_checked.get(ch.name, False),
                        line_width=self.spin_width.value(),
                        unit=self.curve_units.get(ch.name, ch.unit),
                        y_axis=self.curve_axes.get(ch.name, ch.default_y_axis),
                        display_name=self._get_display_name(ch.name),
                    )
                )

        pdt_val = self.spin_pdt_seconds.value()
        return PlotSettings(
            x_column=self.combo_x_axis.currentData(),
            x_in_hours=self.chk_x_hours.isChecked(),
            pdt_seconds=pdt_val if pdt_val > 0 else None,
            title=self.edit_title.text(),
            show_title=self.chk_show_title.isChecked(),
            x_label=self.edit_xlabel.text(),
            y_label=self.edit_ylabel.text(),
            theme=self.combo_plot_theme.currentText(),  # type: ignore[arg-type]
            style_mode=self.combo_line_mode.currentText(),  # type: ignore[arg-type]
            line_width=self.spin_width.value(),
            show_grid=self.chk_grid.isChecked(),
            show_legend=self.chk_legend.isChecked(),
            legend_loc=self.legend_loc,
            legend_manual_xy=self.legend_manual_xy,
            legend_font_size=self.legend_font_size,
            legend_font_color=self.legend_font_color,
            axis_font_family=self.axis_font_family,
            axis_label_size=self.axis_label_size,
            axis_tick_size=self.axis_tick_size,
            curves=curves,
            trendlines=list(self.trendline_results),
            show_trendline_equations=self.show_trendline_equations,
            selected_interval=self.selected_interval,
            active_interval_color=self.active_interval_color,
            saved_intervals=list(self.saved_intervals),
            vlines=list(self.vlines),
            hlines=list(self.hlines),
            text_annotations=list(self.text_annotations),
            arrows=list(self.arrows),
            selected_annotation=self.selected_annotation,
            preview_arrow=self._preview_arrow,
            selected_curve=self.selected_curve,
        )

    def _schedule_render(self) -> None:
        self._render_timer.start()

    def _schedule_presentation_update(self) -> None:
        self._presentation_timer.start()

    def _on_show_title_toggled(self, checked: bool) -> None:
        self.edit_title.setEnabled(checked)
        self._schedule_presentation_update()

    def _update_presentation_only(self) -> None:
        """Met à jour la présentation sans réinitialiser les modifications d'axes."""
        settings = self._collect_settings()
        if self.plot_engine.update_presentation(self.dataset, settings):
            self.canvas.draw_idle()
        else:
            self._render_plot()

    @staticmethod
    def _limits_differ(lim_a: tuple[float, float], lim_b: tuple[float, float]) -> bool:
        return abs(lim_a[0] - lim_b[0]) > 1e-9 or abs(lim_a[1] - lim_b[1]) > 1e-9

    def _render_plot(self) -> None:
        user_xlim: Optional[tuple[float, float]] = None
        user_ylims: dict[str, tuple[float, float]] = {}

        if self.dataset is not None and self._last_auto_limits:
            first_key = next(iter(self._last_auto_limits), None)
            if first_key and self.plot_engine.all_axes:
                cur_xlim = tuple(float(v) for v in self.plot_engine.axes.get_xlim())
                auto_xlim = self._last_auto_limits[first_key][0]
                if self._limits_differ(cur_xlim, auto_xlim):
                    user_xlim = cur_xlim  # type: ignore[assignment]
            for ax_key, ax_obj in self.plot_engine.axis_map.items():
                if ax_key in self._last_auto_limits:
                    cur_ylim = tuple(float(v) for v in ax_obj.get_ylim())
                    auto_ylim = self._last_auto_limits[ax_key][1]
                    if self._limits_differ(cur_ylim, auto_ylim):
                        user_ylims[ax_key] = cur_ylim  # type: ignore[assignment]

        self.trendline_results = self._compute_active_trendlines()
        settings = self._collect_settings()
        self.plot_engine.render(self.dataset, settings)

        self._last_auto_limits = {
            ax_key: (
                tuple(float(v) for v in self.plot_engine.axes.get_xlim()),
                tuple(float(v) for v in ax_obj.get_ylim()),
            )
            for ax_key, ax_obj in self.plot_engine.axis_map.items()
        }  # type: ignore[assignment]

        # Réinitialise la pile de navigation sur les vraies limites automatiques des nouveaux axes
        self.toolbar.update()
        if self.plot_engine.all_axes:
            self.toolbar.push_current()

        if user_xlim is not None and self.plot_engine.all_axes:
            self.plot_engine.axes.set_xlim(user_xlim)
        for ax_key, saved_ylim in user_ylims.items():
            if ax_key in self.plot_engine.axis_map:
                self.plot_engine.axis_map[ax_key].set_ylim(saved_ylim)
        if (user_xlim is not None or user_ylims) and self.plot_engine.all_axes:
            self.toolbar.push_current()

        self.canvas.draw_idle()
        self._refresh_stats_table()
        self._refresh_trendlines_ui()
        self._update_interval_results()

    def reset_axes_view(self) -> bool:
        """Réinitialise le zoom sur X et tous les axes Y (utilisé par le bouton Home)."""
        if not self.plot_engine.reset_view_to_data():
            return False
        self.toolbar.update()
        self.toolbar.push_current()
        self.canvas.draw_idle()
        return True

    def _refresh_stats_table(self) -> None:
        self.table_stats.setRowCount(0)
        if not self.dataset:
            return
        df = self.dataset.dataframe
        row_idx = 0
        for ch in self.dataset.channels:
            if not ch.is_numeric or not self.curve_checked.get(ch.name, False):
                continue
            stats = compute_descriptive_stats(self._get_display_name(ch.name), df[ch.name].to_numpy(dtype=float))
            if stats is None:
                continue
            self.table_stats.insertRow(row_idx)
            values = [
                stats.name,
                str(stats.count),
                f"{stats.minimum:.5g}",
                f"{stats.maximum:.5g}",
                f"{stats.mean:.5g}",
                f"{stats.median:.5g}",
                f"{stats.std_dev:.5g}",
                f"{stats.q25:.4g} / {stats.q75:.4g}",
            ]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                if col_idx > 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table_stats.setItem(row_idx, col_idx, item)
            row_idx += 1
        self._refresh_interval_stats_table()

    @staticmethod
    def _interval_color_name(hex_color: str) -> str:
        names = {
            "#2563EB": "Bleu",
            "#38BDF8": "Bleu",
            "#10B981": "Vert",
            "#F59E0B": "Ambre",
            "#8B5CF6": "Violet",
            "#EC4899": "Rose",
            "#06B6D4": "Cyan",
            "#EF4444": "Rouge",
            "#84CC16": "Lime",
        }
        return names.get(hex_color.upper(), hex_color)

    def _collect_all_intervals_for_stats(self) -> list[SavedInterval]:
        """Retourne tous les intervalles conservés + l'intervalle actif (sans doublon)."""
        items: list[SavedInterval] = list(self.saved_intervals)
        if self.selected_interval is not None:
            lo, hi = min(self.selected_interval), max(self.selected_interval)
            if abs(hi - lo) > 1e-15:
                already = any(
                    abs(min(sv.x_min, sv.x_max) - lo) <= 1e-12 and abs(max(sv.x_min, sv.x_max) - hi) <= 1e-12
                    for sv in items
                )
                if not already:
                    items.append(SavedInterval(x_min=lo, x_max=hi, color=self.active_interval_color))
        return items

    def _refresh_interval_stats_table(self) -> None:
        self.table_interval_stats.setRowCount(0)
        if self.dataset is None:
            self.btn_copy_all_intervals.setEnabled(False)
            return

        intervals = self._collect_all_intervals_for_stats()
        if not intervals:
            self.btn_copy_all_intervals.setEnabled(False)
            return

        df = self.dataset.dataframe
        pdt_val = self.spin_pdt_seconds.value()
        x_vals, is_datetime_x, _, _ = compute_x_series(
            self.dataset,
            x_column=self.combo_x_axis.currentData(),
            x_in_hours=self.chk_x_hours.isChecked(),
            pdt_seconds=pdt_val if pdt_val > 0 else None,
        )

        row_idx = 0
        for idx_int, sv in enumerate(intervals, start=1):
            lo, hi = min(sv.x_min, sv.x_max), max(sv.x_min, sv.x_max)
            if is_datetime_x:
                x_range_str = (
                    f"[{mdates.num2date(lo).strftime('%Y-%m-%d %H:%M:%S')} - "
                    f"{mdates.num2date(hi).strftime('%Y-%m-%d %H:%M:%S')}]"
                )
            else:
                x_range_str = f"[{lo:.5g} - {hi:.5g}]"

            col_hex = sv.color or INTERVAL_PALETTE[0]
            col_name = f"#{idx_int} {self._interval_color_name(col_hex)}"
            pix = QPixmap(12, 12)
            pix.fill(QColor(col_hex))
            col_icon = QIcon(pix)

            for ch in self.dataset.channels:
                if not ch.is_numeric or not self.curve_checked.get(ch.name, False):
                    continue
                res = compute_interval_stats(
                    channel_name=self._get_display_name(ch.name),
                    x_values=x_vals,
                    y_values=df[ch.name].to_numpy(dtype=float),
                    x_min=lo,
                    x_max=hi,
                    is_datetime_x=is_datetime_x,
                )
                self.table_interval_stats.insertRow(row_idx)

                col_item = QTableWidgetItem(col_icon, col_name)
                col_item.setData(Qt.ItemDataRole.UserRole, col_hex)
                self.table_interval_stats.setItem(row_idx, 0, col_item)

                vals = [
                    x_range_str,
                    res.channel_name,
                    str(res.point_count),
                    f"{res.mean:.5g}" if res.mean is not None else "N/D",
                    f"{res.minimum:.5g}" if res.minimum is not None else "N/D",
                    f"{res.maximum:.5g}" if res.maximum is not None else "N/D",
                    f"{res.slope:.5g}" if res.slope is not None else "N/D",
                    f"{res.r_squared:.4f}" if res.r_squared is not None else "N/D",
                ]
                for offset, val in enumerate(vals, start=1):
                    item = QTableWidgetItem(val)
                    if offset >= 3:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.table_interval_stats.setItem(row_idx, offset, item)
                row_idx += 1

        self.btn_copy_all_intervals.setEnabled(row_idx > 0)

    def copy_all_intervals_to_clipboard(self) -> None:
        """Copie le tableau de tous les intervalles (avec couleur) au format tableur ';'."""
        if self.table_interval_stats.rowCount() == 0:
            return
        dec_sep = self.dataset.decimal if self.dataset else "."
        headers = ["Couleur", "Intervalle", "Voie", "Points", "Moyenne", "Min", "Max", "Pente", "R²"]
        lines = [";".join(headers)]
        for r in range(self.table_interval_stats.rowCount()):
            row_cells: list[str] = []
            for c in range(self.table_interval_stats.columnCount()):
                item = self.table_interval_stats.item(r, c)
                txt = item.text() if item is not None else ""
                if dec_sep == "," and c in (1, 4, 5, 6, 7, 8):
                    txt = txt.replace(".", ",")
                row_cells.append(txt)
            lines.append(";".join(row_cells))
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText("\n".join(lines))
            self.status_bar.showMessage("Statistiques de tous les intervalles copiées (séparateur ';').", 4000)

    def _on_x_axis_changed(self) -> None:
        self._last_auto_limits.clear()
        self.clear_interval(re_render=False)
        self._reassign_axes_from_units()

    def _on_pdt_or_hours_changed(self) -> None:
        self._last_auto_limits.clear()
        self.clear_interval(re_render=False)
        self._schedule_render()

    def _on_interval_mode_toggled(self, checked: bool) -> None:
        if checked and getattr(self.toolbar, "mode", ""):
            if self.toolbar.mode == "zoom rect":
                self.toolbar.zoom()
            elif self.toolbar.mode == "pan/zoom":
                self.toolbar.pan()
        self.canvas.setCursor(Qt.CursorShape.CrossCursor if checked else Qt.CursorShape.ArrowCursor)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            if self._arrow_mode is not None:
                self._cancel_arrow_mode()
                return
            if self.selected_annotation is not None:
                self.selected_annotation = None
                self._update_annotations_only()
                return
            if self.selected_curve is not None:
                self._select_curve(None)
                return
        elif event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            focus_w = QApplication.focusWidget()
            if not isinstance(focus_w, (QLineEdit, QDoubleSpinBox, QPlainTextEdit)):
                if self.selected_annotation is not None:
                    self._delete_selected_annotation()
                    return
        super().keyPressEvent(event)

    def _on_mouse_press(self, event) -> None:
        if self.dataset is None:
            return
        if event.button == 3:
            if self._arrow_mode is not None:
                self._cancel_arrow_mode()
                return
            # Menu contextuel légende uniquement sur la légende ; menu axes Y sur les axes verticaux ; menu graphique/courbe ailleurs
            leg = self.plot_engine.legend_obj
            if leg is not None and leg.contains(event)[0]:
                self._open_legend_context_menu()
                return
            if not getattr(self.toolbar, "mode", ""):
                hit_y_axis = self._hit_test_y_axis(event)
                if hit_y_axis is not None:
                    self._open_axis_context_menu(hit_y_axis)
                    return
            if event.inaxes in self.plot_engine.all_axes and not getattr(self.toolbar, "mode", ""):
                hit_ann = self._hit_test_annotation(event)
                if hit_ann is not None:
                    self.selected_annotation = (hit_ann[0], hit_ann[1])
                    self._update_annotations_only()
                hit_curve = self._hit_test_curve(event)
                if hit_curve is not None:
                    self._select_curve(hit_curve[0].name, scroll_table=True)
                self._open_plot_context_menu(event, hit_curve=hit_curve)
            return
        if event.inaxes not in self.plot_engine.all_axes:
            return
        if event.button != 1:
            return

        # 1) Mode placement d'une flèche à la souris
        if self._arrow_mode == "waiting_start":
            ax_obj = self.plot_engine.axis_map.get(self._arrow_axis_key, self.plot_engine.axes)
            x1, y1 = ax_obj.transData.inverted().transform((event.x, event.y))
            self._arrow_mode = "dragging"
            self._arrow_press_px = (float(event.x), float(event.y))
            self._preview_arrow = ArrowAnnotation(
                x1=float(x1),
                y1=float(y1),
                x2=float(x1),
                y2=float(y1),
                axis_key=self._arrow_axis_key,
            )
            self._update_annotations_only()
            return
        if self._arrow_mode == "waiting_end" and self._preview_arrow is not None:
            ax_obj = self.plot_engine.axis_map.get(self._arrow_axis_key, self.plot_engine.axes)
            x2, y2 = ax_obj.transData.inverted().transform((event.x, event.y))
            new_arrow = ArrowAnnotation(
                x1=self._preview_arrow.x1,
                y1=self._preview_arrow.y1,
                x2=float(x2),
                y2=float(y2),
                axis_key=self._arrow_axis_key,
            )
            self._cancel_arrow_mode(update_plot=False)
            self.arrows.append(new_arrow)
            self.selected_annotation = ("arrow", len(self.arrows) - 1)
            self._update_annotations_only()
            return

        ctrl_pressed = bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ControlModifier)
        if ctrl_pressed or self.btn_interval_mode.isChecked():
            if event.xdata is None:
                return
            # Si Zoom/Pan est actif dans la barre Matplotlib et que l'utilisateur maintient Ctrl,
            # on désactive temporairement le mode barre pour éviter tout conflit visuel.
            if ctrl_pressed and getattr(self.toolbar, "mode", ""):
                if self.toolbar.mode == "zoom rect":
                    self.toolbar.zoom()
                elif self.toolbar.mode == "pan/zoom":
                    self.toolbar.pan()

            if (
                self.interval_dialog.chk_keep_intervals.isChecked()
                and self.selected_interval is not None
                and abs(self.selected_interval[1] - self.selected_interval[0]) > 1e-15
            ):
                self.keep_current_interval(update_plot=False)

            self.active_interval_color = self._next_interval_color()
            self._is_selecting_interval = True
            self._interval_anchor_x = float(event.xdata)
            self.selected_interval = (self._interval_anchor_x, self._interval_anchor_x)
            self._refresh_interval_overlay()
            return

        # 2) Sélection et déplacement d'une annotation existante ou sélection d'une courbe
        if not getattr(self.toolbar, "mode", ""):
            leg = self.plot_engine.legend_obj
            if leg is not None and leg.contains(event)[0]:
                return
            hit = self._hit_test_annotation(event)
            if hit is not None:
                kind, idx, part = hit
                self.selected_annotation = (kind, idx)
                self._start_annotation_drag(kind, idx, part, float(event.x), float(event.y))
                self._update_annotations_only()
                return
            if self.selected_annotation is not None:
                self.selected_annotation = None
                self._update_annotations_only()

            hit_curve = self._hit_test_curve(event)
            if hit_curve is not None:
                curve_cfg, _ = hit_curve
                self._select_curve(curve_cfg.name, scroll_table=True)
                self.status_bar.showMessage(f"Courbe sélectionnée : {curve_cfg.label} (axe {curve_cfg.y_axis})", 4000)
                return
            if self.selected_curve is not None:
                self._select_curve(None)

    def _on_mouse_move(self, event) -> None:
        hovered_curve: Optional[tuple[CurveConfig, float]] = None
        if (
            self._arrow_mode is None
            and self._drag_ann_state is None
            and not self._is_selecting_interval
            and not getattr(self.toolbar, "mode", "")
            and event.inaxes in self.plot_engine.all_axes
        ):
            hovered_curve = self._hit_test_curve(event)

        if event.inaxes in self.plot_engine.all_axes and event.xdata is not None and event.ydata is not None:
            if hovered_curve is not None:
                curve_cfg, y_curve = hovered_curve
                ax_lbl = (curve_cfg.y_axis or "y1").upper()
                unit_sfx = f" {curve_cfg.unit}" if curve_cfg.unit else ""
                self.coord_label.setText(
                    f"Curseur : X = {event.xdata:.5g}  |  {ax_lbl} = {y_curve:.5g}{unit_sfx}  •  Voie : {curve_cfg.label}"
                )
            else:
                if event.inaxes == self.plot_engine.axes:
                    y1_val = float(event.ydata)
                else:
                    _, y1_val = self.plot_engine.axes.transData.inverted().transform((event.x, event.y))
                self.coord_label.setText(f"Curseur : X = {event.xdata:.5g}  |  Y1 = {y1_val:.5g}")
        else:
            self.coord_label.setText("Curseur : —")

        if self._arrow_mode in ("dragging", "waiting_end") and self._preview_arrow is not None and event.x is not None:
            ax_obj = self.plot_engine.axis_map.get(self._arrow_axis_key, self.plot_engine.axes)
            x2, y2 = ax_obj.transData.inverted().transform((event.x, event.y))
            self._preview_arrow = replace(self._preview_arrow, x2=float(x2), y2=float(y2))
            self._update_annotations_only()
            return

        if self._drag_ann_state is not None and event.x is not None and event.y is not None:
            self._apply_annotation_drag(float(event.x), float(event.y))
            return

        if self._is_selecting_interval and event.xdata is not None:
            x_cur = float(event.xdata)
            self.selected_interval = (min(self._interval_anchor_x, x_cur), max(self._interval_anchor_x, x_cur))
            self._refresh_interval_overlay()
            self._update_interval_results()
            return

        # Curseur visuel au survol des annotations et courbes
        if self._arrow_mode is not None or self.btn_interval_mode.isChecked():
            self.canvas.setCursor(Qt.CursorShape.CrossCursor)
        elif not getattr(self.toolbar, "mode", "") and event.inaxes in self.plot_engine.all_axes:
            hit = self._hit_test_annotation(event)
            if hit is not None:
                if hit[0] == "vline":
                    self.canvas.setCursor(Qt.CursorShape.SizeHorCursor)
                elif hit[0] == "hline":
                    self.canvas.setCursor(Qt.CursorShape.SizeVerCursor)
                else:
                    self.canvas.setCursor(Qt.CursorShape.SizeAllCursor)
            elif hovered_curve is not None:
                self.canvas.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.canvas.setCursor(Qt.CursorShape.ArrowCursor)

    def _on_mouse_release(self, event) -> None:
        if self._arrow_mode == "dragging" and event.button == 1:
            dx_px = float(event.x or 0.0) - self._arrow_press_px[0]
            dy_px = float(event.y or 0.0) - self._arrow_press_px[1]
            if math.hypot(dx_px, dy_px) < 8.0:
                self._arrow_mode = "waiting_end"
                self.status_bar.showMessage("Cliquez maintenant sur la pointe de la flèche (Échap pour annuler).")
                return
            ax_obj = self.plot_engine.axis_map.get(self._arrow_axis_key, self.plot_engine.axes)
            x2, y2 = ax_obj.transData.inverted().transform((event.x, event.y))
            assert self._preview_arrow is not None
            new_arrow = ArrowAnnotation(
                x1=self._preview_arrow.x1,
                y1=self._preview_arrow.y1,
                x2=float(x2),
                y2=float(y2),
                axis_key=self._arrow_axis_key,
            )
            self._cancel_arrow_mode(update_plot=False)
            self.arrows.append(new_arrow)
            self.selected_annotation = ("arrow", len(self.arrows) - 1)
            self._update_annotations_only()
            return

        if self._drag_ann_state is not None and event.button == 1:
            if event.x is not None and event.y is not None:
                self._apply_annotation_drag(float(event.x), float(event.y))
            self._drag_ann_state = None
            return

        if not self._is_selecting_interval:
            if event.button == 1 and self.plot_engine.legend_obj is not None:
                leg = self.plot_engine.legend_obj
                loc_val = leg._get_loc()
                if isinstance(loc_val, tuple) and len(loc_val) == 2:
                    try:
                        renderer = self.canvas.get_renderer()
                        bbox = leg.get_window_extent(renderer)
                        ax_x, ax_y = self.plot_engine.axes.transAxes.inverted().transform((bbox.x0, bbox.y0))
                        self.legend_loc = "manual"
                        self.legend_manual_xy = (float(ax_x), float(ax_y))
                    except Exception:
                        self.legend_loc = "manual"
                        self.legend_manual_xy = (float(loc_val[0]), float(loc_val[1]))
            return
        if event.button != 1:
            return
        self._is_selecting_interval = False

        if event.xdata is not None:
            x_end = float(event.xdata)
        elif self.selected_interval is not None:
            x_end = self.selected_interval[1]
        else:
            x_end = self._interval_anchor_x

        if abs(x_end - self._interval_anchor_x) <= 1e-15:
            if self.saved_intervals:
                self.selected_interval = None
                self._refresh_interval_overlay()
            else:
                self.clear_interval()
            return

        self.selected_interval = (min(self._interval_anchor_x, x_end), max(self._interval_anchor_x, x_end))
        self._refresh_interval_overlay()
        self._update_interval_results()
        self._show_interval_popup()

    def _update_legend_only(self) -> None:
        """Met à jour la légende sans réinitialiser les axes ni le zoom/pan."""
        if self.dataset is None:
            return
        self.plot_engine.update_legend(self._collect_settings())
        self.canvas.draw_idle()

    def _set_legend_position(self, loc_key: str) -> None:
        self.legend_loc = loc_key
        if loc_key != "manual":
            self.legend_manual_xy = None
        if not self.chk_legend.isChecked():
            self.chk_legend.setChecked(True)
        else:
            self._update_legend_only()

    def _set_legend_font_size(self, size: float) -> None:
        self.legend_font_size = float(size)
        self._update_legend_only()

    def _pick_legend_font_size(self) -> None:
        val, ok = QInputDialog.getDouble(
            self,
            "Taille de police de la légende",
            "Taille (en points) :",
            self.legend_font_size,
            5.0,
            24.0,
            1,
        )
        if ok:
            self._set_legend_font_size(val)

    def _pick_legend_font_color(self) -> None:
        initial = QColor(self.legend_font_color or "#0F172A")
        chosen = QColorDialog.getColor(initial, self, "Couleur de police de la légende")
        if chosen.isValid():
            self.legend_font_color = chosen.name()
            self._update_legend_only()

    def _reset_legend_font_color(self) -> None:
        self.legend_font_color = None
        self._update_legend_only()

    def _build_legend_menu(self) -> QMenu:
        """Construit le menu contextuel de position et de style de la légende."""
        menu = QMenu(self)

        move_menu = menu.addMenu("Déplacer la légende")
        positions = [
            ("Automatique (sans chevauchement)", "best"),
            ("En haut à droite", "upper right"),
            ("En haut à gauche", "upper left"),
            ("En bas à droite", "lower right"),
            ("En bas à gauche", "lower left"),
            ("Au-dessus du graphique (extérieur)", "outside top"),
            ("En dessous du graphique (extérieur)", "outside bottom"),
            ("À droite du graphique (extérieur)", "outside right"),
        ]
        for idx, (label, key) in enumerate(positions):
            if idx == 5:
                move_menu.addSeparator()
            act = QAction(label, move_menu)
            act.setCheckable(True)
            act.setChecked(self.legend_loc == key)
            act.triggered.connect(lambda _=False, k=key: self._set_legend_position(k))
            move_menu.addAction(act)

        move_menu.addSeparator()
        drag_hint = QAction("Astuce : glisser-déposer la légende à la souris", move_menu)
        drag_hint.setEnabled(False)
        move_menu.addAction(drag_hint)

        size_menu = menu.addMenu("Taille de police")
        for pt in (7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 14.0):
            act = QAction(f"{int(pt)} pt", size_menu)
            act.setCheckable(True)
            act.setChecked(abs(self.legend_font_size - pt) < 0.1)
            act.triggered.connect(lambda _=False, s=pt: self._set_legend_font_size(s))
            size_menu.addAction(act)
        size_menu.addSeparator()
        act_custom_size = QAction("Taille personnalisée...", size_menu)
        act_custom_size.triggered.connect(lambda _=False: self._pick_legend_font_size())
        size_menu.addAction(act_custom_size)

        color_menu = menu.addMenu("Couleur de police")
        act_pick_color = QAction("Choisir une couleur...", color_menu)
        act_pick_color.triggered.connect(lambda _=False: self._pick_legend_font_color())
        color_menu.addAction(act_pick_color)
        act_reset_color = QAction("Couleur par défaut du thème", color_menu)
        act_reset_color.setEnabled(self.legend_font_color is not None)
        act_reset_color.triggered.connect(lambda _=False: self._reset_legend_font_color())
        color_menu.addAction(act_reset_color)

        menu.addSeparator()
        act_toggle = QAction("Afficher la légende", menu)
        act_toggle.setCheckable(True)
        act_toggle.setChecked(self.chk_legend.isChecked())
        act_toggle.toggled.connect(self.chk_legend.setChecked)
        menu.addAction(act_toggle)

        return menu

    def _open_legend_context_menu(self) -> None:
        menu = self._build_legend_menu()
        menu.exec(QCursor.pos())

    # --- Menu contextuel des axes verticaux (police & tailles pour tous les axes) ---

    def _hit_test_y_axis(self, event) -> Optional[str]:
        """Détecte un clic sur un axe vertical (trait, graduations ou titre Y)."""
        if event.x is None or event.y is None or not self.plot_engine.axis_map:
            return None
        px, py = float(event.x), float(event.y)
        try:
            renderer = self.canvas.get_renderer()
        except Exception:
            return None

        ordered_keys = self.plot_engine._ordered_axis_keys or list(self.plot_engine.axis_map.keys())
        for idx, axis_key in enumerate(ordered_keys):
            ax_obj = self.plot_engine.axis_map.get(axis_key)
            if ax_obj is None:
                continue
            try:
                bbox = ax_obj.yaxis.get_tightbbox(renderer)
                if bbox is not None:
                    if (
                        (bbox.x0 - 6.0) <= px <= (bbox.x1 + 6.0)
                        and (bbox.y0 - 6.0) <= py <= (bbox.y1 + 6.0)
                    ):
                        return axis_key
            except Exception:
                pass
            try:
                spine_side = "left" if idx == 0 else "right"
                sbbox = ax_obj.spines[spine_side].get_window_extent(renderer)
                if sbbox is not None:
                    if (
                        (sbbox.x0 - 12.0) <= px <= (sbbox.x1 + 12.0)
                        and (sbbox.y0 - 6.0) <= py <= (sbbox.y1 + 6.0)
                    ):
                        return axis_key
            except Exception:
                pass
        return None

    def _set_axis_font_family(self, family: Optional[str]) -> None:
        self.axis_font_family = family
        self._update_presentation_only()

    def _pick_axis_font_family(self) -> None:
        from PySide6.QtGui import QFont

        initial = QFont(self.axis_font_family or "DejaVu Sans", int(self.axis_label_size or 10))
        ok, font = QFontDialog.getFont(initial, self, "Police des axes")
        if ok:
            self._set_axis_font_family(font.family())

    def _set_axis_label_size(self, size: Optional[float]) -> None:
        self.axis_label_size = float(size) if size is not None else None
        self._update_presentation_only()

    def _pick_axis_label_size(self) -> None:
        val, ok = QInputDialog.getDouble(
            self,
            "Taille des titres d'axes",
            "Taille en points (appliquée à tous les axes) :",
            self.axis_label_size or 10.5,
            5.0,
            32.0,
            1,
        )
        if ok:
            self._set_axis_label_size(val)

    def _set_axis_tick_size(self, size: Optional[float]) -> None:
        self.axis_tick_size = float(size) if size is not None else None
        self._update_presentation_only()

    def _pick_axis_tick_size(self) -> None:
        val, ok = QInputDialog.getDouble(
            self,
            "Taille des valeurs d'axes",
            "Taille en points (appliquée à tous les axes) :",
            self.axis_tick_size or 9.5,
            5.0,
            28.0,
            1,
        )
        if ok:
            self._set_axis_tick_size(val)

    def _reset_axis_typography(self) -> None:
        self.axis_font_family = None
        self.axis_label_size = None
        self.axis_tick_size = None
        self._update_presentation_only()

    def _build_axis_context_menu(self, axis_key: str) -> QMenu:
        """Construit le menu contextuel des axes verticaux (police et tailles globales, couleurs conservées)."""
        menu = QMenu(self)

        hdr_act = QAction(f"Axe {axis_key} — Police & tailles (tous les axes)", menu)
        hdr_act.setEnabled(False)
        menu.addAction(hdr_act)
        menu.addSeparator()

        font_menu = menu.addMenu("Police des axes")
        act_font_auto = QAction("Défaut (Matplotlib)", font_menu)
        act_font_auto.setCheckable(True)
        act_font_auto.setChecked(self.axis_font_family is None)
        act_font_auto.triggered.connect(lambda _=False: self._set_axis_font_family(None))
        font_menu.addAction(act_font_auto)
        font_menu.addSeparator()

        common_fonts = [
            "Arial",
            "Calibri",
            "Segoe UI",
            "Times New Roman",
            "DejaVu Sans",
            "Cambria",
            "Verdana",
            "Courier New",
        ]
        for fam in common_fonts:
            act = QAction(fam, font_menu)
            act.setCheckable(True)
            act.setChecked(self.axis_font_family == fam)
            act.triggered.connect(lambda _=False, f=fam: self._set_axis_font_family(f))
            font_menu.addAction(act)
        font_menu.addSeparator()
        act_font_other = QAction("Choisir une autre police...", font_menu)
        act_font_other.triggered.connect(lambda _=False: self._pick_axis_font_family())
        font_menu.addAction(act_font_other)

        lbl_size_menu = menu.addMenu("Taille des titres d'axes")
        act_lbl_auto = QAction("Auto", lbl_size_menu)
        act_lbl_auto.setCheckable(True)
        act_lbl_auto.setChecked(self.axis_label_size is None)
        act_lbl_auto.triggered.connect(lambda _=False: self._set_axis_label_size(None))
        lbl_size_menu.addAction(act_lbl_auto)
        lbl_size_menu.addSeparator()
        for pt in (8.0, 9.0, 10.0, 11.0, 12.0, 14.0, 16.0):
            act = QAction(f"{int(pt)} pt", lbl_size_menu)
            act.setCheckable(True)
            act.setChecked(self.axis_label_size is not None and abs(self.axis_label_size - pt) < 0.05)
            act.triggered.connect(lambda _=False, s=pt: self._set_axis_label_size(s))
            lbl_size_menu.addAction(act)
        lbl_size_menu.addSeparator()
        act_lbl_other = QAction("Autre taille...", lbl_size_menu)
        act_lbl_other.triggered.connect(lambda _=False: self._pick_axis_label_size())
        lbl_size_menu.addAction(act_lbl_other)

        tick_size_menu = menu.addMenu("Taille des valeurs (graduations)")
        act_tick_auto = QAction("Auto", tick_size_menu)
        act_tick_auto.setCheckable(True)
        act_tick_auto.setChecked(self.axis_tick_size is None)
        act_tick_auto.triggered.connect(lambda _=False: self._set_axis_tick_size(None))
        tick_size_menu.addAction(act_tick_auto)
        tick_size_menu.addSeparator()
        for pt in (7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 14.0):
            act = QAction(f"{int(pt)} pt", tick_size_menu)
            act.setCheckable(True)
            act.setChecked(self.axis_tick_size is not None and abs(self.axis_tick_size - pt) < 0.05)
            act.triggered.connect(lambda _=False, s=pt: self._set_axis_tick_size(s))
            tick_size_menu.addAction(act)
        tick_size_menu.addSeparator()
        act_tick_other = QAction("Autre taille...", tick_size_menu)
        act_tick_other.triggered.connect(lambda _=False: self._pick_axis_tick_size())
        tick_size_menu.addAction(act_tick_other)

        menu.addSeparator()
        act_reset_axes = QAction("Réinitialiser la police et les tailles", menu)
        act_reset_axes.triggered.connect(lambda _=False: self._reset_axis_typography())
        menu.addAction(act_reset_axes)

        return menu

    def _open_axis_context_menu(self, axis_key: str) -> None:
        menu = self._build_axis_context_menu(axis_key)
        menu.exec(QCursor.pos())

    # --- Menu contextuel du graphique (lignes repères & zones de texte) ---

    def _update_annotations_only(self) -> None:
        """Met à jour uniquement les annotations sans réinitialiser les axes ni le zoom."""
        if self.dataset is None:
            return
        self.plot_engine.update_annotations(self._collect_settings())
        self.canvas.draw_idle()

    def add_vertical_line(
        self,
        x: float,
        color: str = "#EF4444",
        linestyle: str = "--",
        linewidth: float = 1.6,
        label: str = "",
    ) -> None:
        self.vlines.append(
            VerticalLineAnnotation(x=x, color=color, linestyle=linestyle, linewidth=linewidth, label=label)
        )
        self._update_annotations_only()

    def add_horizontal_line(
        self,
        y: float,
        axis_key: str = "y1",
        color: str = "#10B981",
        linestyle: str = "--",
        linewidth: float = 1.6,
        label: str = "",
    ) -> None:
        self.hlines.append(
            HorizontalLineAnnotation(
                y=y, axis_key=axis_key, color=color, linestyle=linestyle, linewidth=linewidth, label=label
            )
        )
        self._update_annotations_only()

    def add_text_annotation(
        self,
        x: float,
        y: float,
        text: str,
        axis_key: str = "y1",
        color: Optional[str] = None,
        font_size: float = 10.0,
        show_box: bool = True,
    ) -> None:
        if not text.strip():
            return
        self.text_annotations.append(
            TextAnnotation(
                x=x,
                y=y,
                text=text.strip(),
                axis_key=axis_key,
                color=color,
                font_size=font_size,
                show_box=show_box,
            )
        )
        self._update_annotations_only()

    def add_arrow_annotation(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        axis_key: str = "y1",
        color: str = "#F59E0B",
        linewidth: float = 2.0,
        label: str = "",
    ) -> None:
        self.arrows.append(
            ArrowAnnotation(
                x1=x1, y1=y1, x2=x2, y2=y2, axis_key=axis_key, color=color, linewidth=linewidth, label=label
            )
        )
        self.selected_annotation = ("arrow", len(self.arrows) - 1)
        self._update_annotations_only()

    def clear_annotations(self) -> None:
        self.vlines.clear()
        self.hlines.clear()
        self.text_annotations.clear()
        self.arrows.clear()
        self.selected_annotation = None
        self._drag_ann_state = None
        self._cancel_arrow_mode(update_plot=False)
        self._update_annotations_only()

    def start_arrow_placement(self, axis_key: str = "y1") -> None:
        """Active le mode placement interactif d'une flèche à la souris."""
        if self.dataset is None:
            return
        if getattr(self.toolbar, "mode", ""):
            if self.toolbar.mode == "zoom rect":
                self.toolbar.zoom()
            elif self.toolbar.mode == "pan/zoom":
                self.toolbar.pan()
        self._arrow_mode = "waiting_start"
        self._arrow_axis_key = axis_key if axis_key in self.plot_engine.axis_map else "y1"
        self._preview_arrow = None
        self.canvas.setCursor(Qt.CursorShape.CrossCursor)
        self.status_bar.showMessage(
            "Mode flèche : cliquez et glissez du point de départ vers la pointe (Échap ou clic droit pour annuler)."
        )

    def _cancel_arrow_mode(self, update_plot: bool = True) -> None:
        self._arrow_mode = None
        self._preview_arrow = None
        self.canvas.setCursor(
            Qt.CursorShape.CrossCursor if self.btn_interval_mode.isChecked() else Qt.CursorShape.ArrowCursor
        )
        if update_plot:
            self._update_annotations_only()
            self.status_bar.showMessage("Placement de flèche annulé.", 2500)

    @staticmethod
    def _dist_point_to_segment(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
        dx, dy = x2 - x1, y2 - y1
        len_sq = dx * dx + dy * dy
        if len_sq <= 1e-12:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / len_sq))
        proj_x, proj_y = x1 + t * dx, y1 + t * dy
        return math.hypot(px - proj_x, py - proj_y)

    def _hit_test_annotation(self, event) -> Optional[tuple[str, int, str]]:
        """Détecte si la souris survole une annotation (flèche, texte, ligne V/H)."""
        if event.x is None or event.y is None or not self.plot_engine.all_axes:
            return None
        px, py = float(event.x), float(event.y)

        # 1) Poignées (départ / pointe) des flèches
        for idx in range(len(self.arrows) - 1, -1, -1):
            a = self.arrows[idx]
            target_ax = self.plot_engine.axis_map.get(a.axis_key, self.plot_engine.axes)
            d1 = target_ax.transData.transform((a.x1, a.y1))
            d2 = target_ax.transData.transform((a.x2, a.y2))
            if math.hypot(px - d2[0], py - d2[1]) <= 11.0:
                return ("arrow", idx, "tip")
            if math.hypot(px - d1[0], py - d1[1]) <= 11.0:
                return ("arrow", idx, "tail")

        # 2) Zones de texte
        try:
            renderer = self.canvas.get_renderer()
        except Exception:
            renderer = None
        if renderer is not None:
            for idx in range(len(self.plot_engine._text_artist_pairs) - 1, -1, -1):
                _, mpl_ann = self.plot_engine._text_artist_pairs[idx]
                try:
                    bbox = mpl_ann.get_window_extent(renderer)
                    if (bbox.xmin - 4.0) <= px <= (bbox.xmax + 4.0) and (bbox.ymin - 4.0) <= py <= (bbox.ymax + 4.0):
                        return ("text", idx, "body")
                except Exception:
                    pass

        # 3) Corps des flèches
        for idx in range(len(self.arrows) - 1, -1, -1):
            a = self.arrows[idx]
            target_ax = self.plot_engine.axis_map.get(a.axis_key, self.plot_engine.axes)
            d1 = target_ax.transData.transform((a.x1, a.y1))
            d2 = target_ax.transData.transform((a.x2, a.y2))
            if self._dist_point_to_segment(px, py, d1[0], d1[1], d2[0], d2[1]) <= 9.0:
                return ("arrow", idx, "body")

        # 4) Lignes verticales
        for idx in range(len(self.vlines) - 1, -1, -1):
            v = self.vlines[idx]
            vx_disp, _ = self.plot_engine.axes.transData.transform((v.x, 0.0))
            if abs(px - vx_disp) <= 8.0:
                return ("vline", idx, "body")

        # 5) Lignes horizontales
        for idx in range(len(self.hlines) - 1, -1, -1):
            h = self.hlines[idx]
            target_ax = self.plot_engine.axis_map.get(h.axis_key, self.plot_engine.axes)
            _, hy_disp = target_ax.transData.transform((0.0, h.y))
            if abs(py - hy_disp) <= 8.0:
                return ("hline", idx, "body")

        return None

    def _start_annotation_drag(self, kind: str, idx: int, part: str, start_px: float, start_py: float) -> None:
        if kind == "vline" and 0 <= idx < len(self.vlines):
            ax_obj = self.plot_engine.axes
            orig = self.vlines[idx]
        elif kind == "hline" and 0 <= idx < len(self.hlines):
            orig = self.hlines[idx]
            ax_obj = self.plot_engine.axis_map.get(orig.axis_key, self.plot_engine.axes)
        elif kind == "text" and 0 <= idx < len(self.text_annotations):
            orig = self.text_annotations[idx]
            ax_obj = self.plot_engine.axis_map.get(orig.axis_key, self.plot_engine.axes)
        elif kind == "arrow" and 0 <= idx < len(self.arrows):
            orig = self.arrows[idx]
            ax_obj = self.plot_engine.axis_map.get(orig.axis_key, self.plot_engine.axes)
        else:
            return

        sx, sy = ax_obj.transData.inverted().transform((start_px, start_py))
        self._drag_ann_state = {
            "kind": kind,
            "index": idx,
            "part": part,
            "ax": ax_obj,
            "start_data": (float(sx), float(sy)),
            "orig": orig,
        }

    def _apply_annotation_drag(self, cur_px: float, cur_py: float) -> None:
        if self._drag_ann_state is None:
            return
        kind = self._drag_ann_state["kind"]
        idx = self._drag_ann_state["index"]
        part = self._drag_ann_state["part"]
        ax_obj = self._drag_ann_state["ax"]
        sx, sy = self._drag_ann_state["start_data"]
        orig = self._drag_ann_state["orig"]

        cx, cy = ax_obj.transData.inverted().transform((cur_px, cur_py))
        dx, dy = float(cx) - sx, float(cy) - sy

        if kind == "vline" and 0 <= idx < len(self.vlines):
            self.vlines[idx] = replace(orig, x=orig.x + dx)
        elif kind == "hline" and 0 <= idx < len(self.hlines):
            self.hlines[idx] = replace(orig, y=orig.y + dy)
        elif kind == "text" and 0 <= idx < len(self.text_annotations):
            self.text_annotations[idx] = replace(orig, x=orig.x + dx, y=orig.y + dy)
        elif kind == "arrow" and 0 <= idx < len(self.arrows):
            if part == "tail":
                self.arrows[idx] = replace(orig, x1=orig.x1 + dx, y1=orig.y1 + dy)
            elif part == "tip":
                self.arrows[idx] = replace(orig, x2=orig.x2 + dx, y2=orig.y2 + dy)
            else:
                self.arrows[idx] = replace(
                    orig,
                    x1=orig.x1 + dx,
                    y1=orig.y1 + dy,
                    x2=orig.x2 + dx,
                    y2=orig.y2 + dy,
                )
        self._update_annotations_only()

    def _delete_selected_annotation(self) -> None:
        if self.selected_annotation is None:
            return
        kind, idx = self.selected_annotation
        self.selected_annotation = None
        if kind == "vline":
            self._remove_vline(idx)
        elif kind == "hline":
            self._remove_hline(idx)
        elif kind == "text":
            self._remove_text(idx)
        elif kind == "arrow":
            self._remove_arrow(idx)

    def _recolor_selected_annotation(self) -> None:
        if self.selected_annotation is None:
            return
        kind, idx = self.selected_annotation
        current = "#2563EB"
        if kind == "vline" and 0 <= idx < len(self.vlines):
            current = self.vlines[idx].color
        elif kind == "hline" and 0 <= idx < len(self.hlines):
            current = self.hlines[idx].color
        elif kind == "text" and 0 <= idx < len(self.text_annotations):
            current = self.text_annotations[idx].color or "#0F172A"
        elif kind == "arrow" and 0 <= idx < len(self.arrows):
            current = self.arrows[idx].color

        chosen = QColorDialog.getColor(QColor(current), self, "Couleur de l'annotation")
        if not chosen.isValid():
            return
        hex_col = chosen.name()
        if kind == "vline" and 0 <= idx < len(self.vlines):
            self.vlines[idx] = replace(self.vlines[idx], color=hex_col)
        elif kind == "hline" and 0 <= idx < len(self.hlines):
            self.hlines[idx] = replace(self.hlines[idx], color=hex_col)
        elif kind == "text" and 0 <= idx < len(self.text_annotations):
            self.text_annotations[idx] = replace(self.text_annotations[idx], color=hex_col)
        elif kind == "arrow" and 0 <= idx < len(self.arrows):
            self.arrows[idx] = replace(self.arrows[idx], color=hex_col)
        self._update_annotations_only()

    def _compute_click_coordinates(self, event) -> tuple[float, dict[str, float]]:
        """Calcule la coordonnée X et les Y correspondants pour chaque axe Y actif."""
        x_val = float(event.xdata) if event.xdata is not None else 0.0
        y_by_axis: dict[str, float] = {}
        for ax_key, ax_obj in self.plot_engine.axis_map.items():
            try:
                _, y_conv = ax_obj.transData.inverted().transform((event.x, event.y))
                y_by_axis[ax_key] = float(y_conv)
            except Exception:
                if event.ydata is not None:
                    y_by_axis[ax_key] = float(event.ydata)
        if not y_by_axis:
            y_by_axis["y1"] = float(event.ydata) if event.ydata is not None else 0.0
        return x_val, y_by_axis

    def _hit_test_curve(self, event) -> Optional[tuple[CurveConfig, float]]:
        """Retourne la courbe tracée sous le curseur et sa valeur Y sur son axe."""
        if event.x is None or event.y is None or not self.plot_engine._curve_artists:
            return None
        for curve_cfg, line, target_ax, _ in reversed(self.plot_engine._curve_artists):
            try:
                hit, _ = line.contains(event)
            except Exception:
                hit = False
            if hit:
                try:
                    _, y_val = target_ax.transData.inverted().transform((event.x, event.y))
                except Exception:
                    y_val = float(event.ydata) if event.ydata is not None else 0.0
                return curve_cfg, float(y_val)
        return None

    def _select_curve(self, channel_name: Optional[str], *, scroll_table: bool = False) -> None:
        """Sélectionne une courbe sur le graphe et synchronise la ligne du tableau."""
        self.selected_curve = channel_name
        if self.dataset is not None:
            self.plot_engine.update_curve_highlight(
                channel_name,
                self.combo_plot_theme.currentText(),  # type: ignore[arg-type]
            )
            self.canvas.draw_idle()
        if scroll_table and channel_name is not None:
            for row in range(self.table_channels.rowCount()):
                item = self.table_channels.item(row, 2)
                if item is not None and item.data(Qt.ItemDataRole.UserRole) == channel_name:
                    self.table_channels.selectRow(row)
                    self.table_channels.scrollToItem(item)
                    break

    def _hide_curve_by_name(self, channel_name: str) -> None:
        """Décoche une courbe directement depuis le menu contextuel du graphe."""
        if self.selected_curve == channel_name:
            self.selected_curve = None
        for row in range(self.table_channels.rowCount()):
            item = self.table_channels.item(row, 0)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == channel_name:
                item.setCheckState(Qt.CheckState.Unchecked)
                break

    def _recolor_curve_by_name(self, channel_name: str) -> None:
        """Ouvre le sélecteur de couleur pour une courbe cliquée sur le graphe."""
        for row in range(self.table_channels.rowCount()):
            item = self.table_channels.item(row, 2)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == channel_name:
                btn = self.table_channels.cellWidget(row, 1)
                if isinstance(btn, QPushButton):
                    self._pick_curve_color(channel_name, btn)
                break

    def _build_plot_context_menu(
        self,
        x_val: float,
        y_by_axis: dict[str, float],
        hit_curve: Optional[tuple[CurveConfig, float]] = None,
    ) -> QMenu:
        """Construit le menu contextuel du graphique (hors légende)."""
        menu = QMenu(self)

        first_ax = next(iter(y_by_axis.keys()))
        if hit_curve is not None:
            curve_cfg, y_curve = hit_curve
            pix = QPixmap(12, 12)
            pix.fill(QColor(curve_cfg.color))
            curve_act = QAction(QIcon(pix), f"Voie : {curve_cfg.label}", menu)
            curve_act.setEnabled(False)
            menu.addAction(curve_act)

            unit_part = f" ({curve_cfg.unit})" if curve_cfg.unit else ""
            meta_act = QAction(f"Axe : {curve_cfg.y_axis}{unit_part}  |  Y ≈ {y_curve:.5g}", menu)
            meta_act.setEnabled(False)
            menu.addAction(meta_act)

            act_col_curve = QAction("Changer la couleur de cette voie...", menu)
            act_col_curve.triggered.connect(lambda _=False, n=curve_cfg.name: self._recolor_curve_by_name(n))
            menu.addAction(act_col_curve)

            act_hide_curve = QAction("Masquer cette courbe", menu)
            act_hide_curve.triggered.connect(lambda _=False, n=curve_cfg.name: self._hide_curve_by_name(n))
            menu.addAction(act_hide_curve)

            default_scope: TrendScope = (
                "interval"
                if self.selected_interval is not None
                else ("visible" if self._is_x_zoomed() else "full")
            )
            scope_suffix = (
                " (intervalle)"
                if default_scope == "interval"
                else (" (zone zoomée)" if default_scope == "visible" else "")
            )
            trend_menu = menu.addMenu("Courbe de tendance")
            act_tr_lin = QAction(f"Linéaire (y = a·x + b){scope_suffix}", trend_menu)
            act_tr_lin.triggered.connect(
                lambda _=False, n=curve_cfg.name, sc=default_scope: self.add_trendline(n, "linear", scope=sc)
            )
            trend_menu.addAction(act_tr_lin)

            act_tr_p2 = QAction(f"Polynomiale (degré 2){scope_suffix}", trend_menu)
            act_tr_p2.triggered.connect(
                lambda _=False, n=curve_cfg.name, sc=default_scope: self.add_trendline(
                    n, "polynomial", degree=2, scope=sc
                )
            )
            trend_menu.addAction(act_tr_p2)

            act_tr_p3 = QAction(f"Polynomiale (degré 3){scope_suffix}", trend_menu)
            act_tr_p3.triggered.connect(
                lambda _=False, n=curve_cfg.name, sc=default_scope: self.add_trendline(
                    n, "polynomial", degree=3, scope=sc
                )
            )
            trend_menu.addAction(act_tr_p3)

            act_tr_exp = QAction(f"Exponentielle (y = a·e^(b·x)){scope_suffix}", trend_menu)
            act_tr_exp.triggered.connect(
                lambda _=False, n=curve_cfg.name, sc=default_scope: self.add_trendline(n, "exponential", scope=sc)
            )
            trend_menu.addAction(act_tr_exp)

            act_tr_tau = QAction(f"Constante de temps τ (1er ordre){scope_suffix}", trend_menu)
            act_tr_tau.triggered.connect(
                lambda _=False, n=curve_cfg.name, sc=default_scope: self.add_trendline(n, "time_constant", scope=sc)
            )
            trend_menu.addAction(act_tr_tau)

            act_tr_ma = QAction(f"Moyenne mobile (n = 5){scope_suffix}", trend_menu)
            act_tr_ma.triggered.connect(
                lambda _=False, n=curve_cfg.name, sc=default_scope: self.add_trendline(
                    n, "moving_average", window=5, scope=sc
                )
            )
            trend_menu.addAction(act_tr_ma)

            if default_scope != "full":
                trend_menu.addSeparator()
                act_tr_full = QAction("Linéaire (courbe complète)", trend_menu)
                act_tr_full.triggered.connect(
                    lambda _=False, n=curve_cfg.name: self.add_trendline(n, "linear", scope="full")
                )
                trend_menu.addAction(act_tr_full)

            trend_menu.addSeparator()
            act_tr_cfg = QAction("Configurer / Équations & R²...", trend_menu)
            act_tr_cfg.triggered.connect(lambda _=False, n=curve_cfg.name: self._show_trendlines_dialog(n))
            trend_menu.addAction(act_tr_cfg)

            if any(s.channel_name == curve_cfg.name for s in self.trendline_specs):
                act_tr_del = QAction("Supprimer les tendances de cette voie", trend_menu)
                act_tr_del.triggered.connect(
                    lambda _=False, n=curve_cfg.name: self.remove_trendlines_for_channel(n)
                )
                trend_menu.addAction(act_tr_del)

            menu.addSeparator()

        if self.selected_annotation is not None:
            sel_act = QAction("Élément sélectionné : glisser pour déplacer", menu)
            sel_act.setEnabled(False)
            menu.addAction(sel_act)
            if self.selected_annotation[0] == "text":
                t_idx = self.selected_annotation[1]
                if 0 <= t_idx < len(self.text_annotations):
                    act_box = QAction("Entourage (cadre) du texte", menu)
                    act_box.setCheckable(True)
                    act_box.setChecked(self.text_annotations[t_idx].show_box)
                    act_box.toggled.connect(lambda checked, i=t_idx: self._set_text_annotation_box(i, checked))
                    menu.addAction(act_box)
            act_col = QAction("Changer la couleur de la sélection...", menu)
            act_col.triggered.connect(lambda _=False: self._recolor_selected_annotation())
            menu.addAction(act_col)
            act_del = QAction("Supprimer l'élément sélectionné (Suppr)", menu)
            act_del.triggered.connect(lambda _=False: self._delete_selected_annotation())
            menu.addAction(act_del)
            menu.addSeparator()

        info_act = QAction(f"Position : X = {x_val:.5g}  |  {first_ax} = {y_by_axis[first_ax]:.5g}", menu)
        info_act.setEnabled(False)
        menu.addAction(info_act)
        menu.addSeparator()

        act_arrow = QAction("Tracer une flèche (à la souris)...", menu)
        act_arrow.triggered.connect(lambda _=False, axk=first_ax: self.start_arrow_placement(axk))
        menu.addAction(act_arrow)

        act_vline = QAction("Tracer une ligne verticale...", menu)
        act_vline.triggered.connect(lambda _=False, x=x_val: self._prompt_add_vline(x))
        menu.addAction(act_vline)

        act_hline = QAction("Tracer une ligne horizontale...", menu)
        act_hline.triggered.connect(lambda _=False, ym=dict(y_by_axis): self._prompt_add_hline(ym))
        menu.addAction(act_hline)

        act_text = QAction("Ajouter une zone de texte...", menu)
        act_text.triggered.connect(lambda _=False, x=x_val, ym=dict(y_by_axis): self._prompt_add_text(x, ym))
        menu.addAction(act_text)

        if self.vlines or self.hlines or self.text_annotations or self.arrows:
            menu.addSeparator()
            del_menu = menu.addMenu("Supprimer une annotation")
            for idx, a in enumerate(self.arrows):
                lbl = f"Flèche ({a.axis_key}) : ({a.x1:.4g},{a.y1:.4g}) → ({a.x2:.4g},{a.y2:.4g})"
                act = QAction(lbl, del_menu)
                act.triggered.connect(lambda _=False, i=idx: self._remove_arrow(i))
                del_menu.addAction(act)
            for idx, v in enumerate(self.vlines):
                lbl = f"Ligne V : X = {v.x:.5g}" + (f" ({v.label})" if v.label else "")
                act = QAction(lbl, del_menu)
                act.triggered.connect(lambda _=False, i=idx: self._remove_vline(i))
                del_menu.addAction(act)
            for idx, h in enumerate(self.hlines):
                lbl = f"Ligne H ({h.axis_key}) : Y = {h.y:.5g}" + (f" ({h.label})" if h.label else "")
                act = QAction(lbl, del_menu)
                act.triggered.connect(lambda _=False, i=idx: self._remove_hline(i))
                del_menu.addAction(act)
            for idx, t in enumerate(self.text_annotations):
                preview = t.text.replace("\n", " ")[:28]
                act = QAction(f"Texte : « {preview} »", del_menu)
                act.triggered.connect(lambda _=False, i=idx: self._remove_text(i))
                del_menu.addAction(act)

            act_clear_all = QAction("Effacer toutes les annotations", menu)
            act_clear_all.triggered.connect(lambda _=False: self.clear_annotations())
            menu.addAction(act_clear_all)

        return menu

    def _open_plot_context_menu(
        self,
        event,
        hit_curve: Optional[tuple[CurveConfig, float]] = None,
    ) -> None:
        x_val, y_by_axis = self._compute_click_coordinates(event)
        menu = self._build_plot_context_menu(x_val, y_by_axis, hit_curve=hit_curve)
        menu.exec(QCursor.pos())

    def _remove_arrow(self, idx: int) -> None:
        if 0 <= idx < len(self.arrows):
            self.arrows.pop(idx)
            if self.selected_annotation == ("arrow", idx):
                self.selected_annotation = None
            self._update_annotations_only()

    def _remove_vline(self, idx: int) -> None:
        if 0 <= idx < len(self.vlines):
            self.vlines.pop(idx)
            if self.selected_annotation == ("vline", idx):
                self.selected_annotation = None
            self._update_annotations_only()

    def _remove_hline(self, idx: int) -> None:
        if 0 <= idx < len(self.hlines):
            self.hlines.pop(idx)
            if self.selected_annotation == ("hline", idx):
                self.selected_annotation = None
            self._update_annotations_only()

    def _remove_text(self, idx: int) -> None:
        if 0 <= idx < len(self.text_annotations):
            self.text_annotations.pop(idx)
            if self.selected_annotation == ("text", idx):
                self.selected_annotation = None
            self._update_annotations_only()

    def _set_text_annotation_box(self, idx: int, show_box: bool) -> None:
        if 0 <= idx < len(self.text_annotations):
            self.text_annotations[idx].show_box = bool(show_box)
            self._update_annotations_only()

    def _prompt_add_vline(self, default_x: float) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Tracer une ligne verticale")
        dlg.resize(340, 210)
        form = QFormLayout(dlg)

        spin_x = QDoubleSpinBox()
        spin_x.setRange(-1e12, 1e12)
        spin_x.setDecimals(4)
        spin_x.setValue(default_x)
        form.addRow("Position X :", spin_x)

        edit_lbl = QLineEdit()
        edit_lbl.setPlaceholderText("Libellé optionnel (ex: Début plateau)")
        form.addRow("Libellé :", edit_lbl)

        combo_style = QComboBox()
        styles = [("Tiret (--)", "--"), ("Continu (-)", "-"), ("Pointillé (:)", ":"), ("Tiret-point (-.)", "-.")]
        for name, code in styles:
            combo_style.addItem(name, code)
        form.addRow("Style :", combo_style)

        spin_lw = QDoubleSpinBox()
        spin_lw.setRange(0.5, 6.0)
        spin_lw.setSingleStep(0.5)
        spin_lw.setValue(1.6)
        spin_lw.setSuffix(" px")
        form.addRow("Épaisseur :", spin_lw)

        chosen_color = "#EF4444"
        btn_col = QPushButton("Choisir couleur")
        self._style_color_button(btn_col, chosen_color)

        def _pick_col() -> None:
            nonlocal chosen_color
            c = QColorDialog.getColor(QColor(chosen_color), dlg, "Couleur de la ligne")
            if c.isValid():
                chosen_color = c.name()
                self._style_color_button(btn_col, chosen_color)

        btn_col.clicked.connect(_pick_col)
        form.addRow("Couleur :", btn_col)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addRow(buttons)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.add_vertical_line(
                x=spin_x.value(),
                color=chosen_color,
                linestyle=combo_style.currentData(),
                linewidth=spin_lw.value(),
                label=edit_lbl.text(),
            )

    def _prompt_add_hline(self, y_by_axis: dict[str, float]) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Tracer une ligne horizontale")
        dlg.resize(350, 240)
        form = QFormLayout(dlg)

        combo_axis = QComboBox()
        for ax_key in y_by_axis:
            ax_obj = self.plot_engine.axis_map.get(ax_key)
            ax_lbl = ax_obj.get_ylabel() if ax_obj is not None else ax_key
            combo_axis.addItem(f"{ax_key} — {ax_lbl}" if ax_lbl else ax_key, ax_key)
        form.addRow("Axe Y :", combo_axis)

        spin_y = QDoubleSpinBox()
        spin_y.setRange(-1e12, 1e12)
        spin_y.setDecimals(4)
        first_key = combo_axis.currentData()
        spin_y.setValue(y_by_axis.get(first_key, 0.0))
        combo_axis.currentIndexChanged.connect(
            lambda _i: spin_y.setValue(y_by_axis.get(combo_axis.currentData(), 0.0))
        )
        form.addRow("Position Y :", spin_y)

        edit_lbl = QLineEdit()
        edit_lbl.setPlaceholderText("Libellé optionnel (ex: Seuil consigne)")
        form.addRow("Libellé :", edit_lbl)

        combo_style = QComboBox()
        styles = [("Tiret (--)", "--"), ("Continu (-)", "-"), ("Pointillé (:)", ":"), ("Tiret-point (-.)", "-.")]
        for name, code in styles:
            combo_style.addItem(name, code)
        form.addRow("Style :", combo_style)

        spin_lw = QDoubleSpinBox()
        spin_lw.setRange(0.5, 6.0)
        spin_lw.setSingleStep(0.5)
        spin_lw.setValue(1.6)
        spin_lw.setSuffix(" px")
        form.addRow("Épaisseur :", spin_lw)

        chosen_color = "#10B981"
        btn_col = QPushButton("Choisir couleur")
        self._style_color_button(btn_col, chosen_color)

        def _pick_col() -> None:
            nonlocal chosen_color
            c = QColorDialog.getColor(QColor(chosen_color), dlg, "Couleur de la ligne")
            if c.isValid():
                chosen_color = c.name()
                self._style_color_button(btn_col, chosen_color)

        btn_col.clicked.connect(_pick_col)
        form.addRow("Couleur :", btn_col)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addRow(buttons)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.add_horizontal_line(
                y=spin_y.value(),
                axis_key=combo_axis.currentData(),
                color=chosen_color,
                linestyle=combo_style.currentData(),
                linewidth=spin_lw.value(),
                label=edit_lbl.text(),
            )

    def _prompt_add_text(self, default_x: float, y_by_axis: dict[str, float]) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Ajouter une zone de texte")
        dlg.resize(390, 290)
        form = QFormLayout(dlg)

        combo_axis = QComboBox()
        for ax_key in y_by_axis:
            ax_obj = self.plot_engine.axis_map.get(ax_key)
            ax_lbl = ax_obj.get_ylabel() if ax_obj is not None else ax_key
            combo_axis.addItem(f"{ax_key} — {ax_lbl}" if ax_lbl else ax_key, ax_key)
        form.addRow("Axe Y :", combo_axis)

        spin_x = QDoubleSpinBox()
        spin_x.setRange(-1e12, 1e12)
        spin_x.setDecimals(4)
        spin_x.setValue(default_x)
        form.addRow("Position X :", spin_x)

        spin_y = QDoubleSpinBox()
        spin_y.setRange(-1e12, 1e12)
        spin_y.setDecimals(4)
        spin_y.setValue(y_by_axis.get(combo_axis.currentData(), 0.0))
        combo_axis.currentIndexChanged.connect(
            lambda _i: spin_y.setValue(y_by_axis.get(combo_axis.currentData(), 0.0))
        )
        form.addRow("Position Y :", spin_y)

        txt_edit = QPlainTextEdit()
        txt_edit.setPlaceholderText("Saisissez votre annotation...")
        txt_edit.setMaximumHeight(90)
        form.addRow("Texte :", txt_edit)

        spin_size = QDoubleSpinBox()
        spin_size.setRange(6.0, 24.0)
        spin_size.setSingleStep(1.0)
        spin_size.setValue(10.0)
        spin_size.setSuffix(" pt")
        form.addRow("Taille :", spin_size)

        chosen_color: Optional[str] = None
        btn_col = QPushButton("Défaut du thème")

        def _pick_col() -> None:
            nonlocal chosen_color
            c = QColorDialog.getColor(QColor(chosen_color or "#0F172A"), dlg, "Couleur du texte")
            if c.isValid():
                chosen_color = c.name()
                btn_col.setText(chosen_color)
                self._style_color_button(btn_col, chosen_color)

        btn_col.clicked.connect(_pick_col)
        form.addRow("Couleur :", btn_col)

        chk_box = QCheckBox("Afficher un cadre autour du texte")
        chk_box.setChecked(True)
        form.addRow("Entourage :", chk_box)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addRow(buttons)

        txt_edit.setFocus()
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.add_text_annotation(
                x=spin_x.value(),
                y=spin_y.value(),
                text=txt_edit.toPlainText(),
                axis_key=combo_axis.currentData(),
                color=chosen_color,
                font_size=spin_size.value(),
                show_box=chk_box.isChecked(),
            )

    def _show_interval_popup(self) -> None:
        """Affiche et met au premier plan la fenêtre pop-up des résultats."""
        if self.selected_interval is None:
            return
        self.interval_dialog.show()
        self.interval_dialog.raise_()
        self.interval_dialog.activateWindow()

    def _next_interval_color(self) -> str:
        """Retourne la couleur suivante de la palette (bleu transparent par défaut pour le 1er)."""
        return INTERVAL_PALETTE[len(self.saved_intervals) % len(INTERVAL_PALETTE)]

    def _refresh_interval_overlay(self) -> None:
        self.plot_engine.set_interval_highlight(
            self.selected_interval,
            self.combo_plot_theme.currentText(),  # type: ignore[arg-type]
            saved_intervals=self.saved_intervals,
            active_color=self.active_interval_color,
        )
        self.canvas.draw_idle()

    def _update_saved_intervals_badge(self) -> None:
        n = len(self.saved_intervals)
        self.interval_dialog.lbl_saved_count.setText(f"{n} conservé(s)" if n > 0 else "")
        self.btn_clear_interval.setEnabled(self.selected_interval is not None or n > 0)

    def keep_current_interval(self, *, update_plot: bool = True) -> Optional[SavedInterval]:
        """Conserve l'intervalle actif sur le graphique et prépare une nouvelle couleur pour le suivant."""
        if self.selected_interval is None:
            return None
        lo, hi = min(self.selected_interval), max(self.selected_interval)
        if abs(hi - lo) <= 1e-15:
            return None

        # Évite de dupliquer exactement le dernier intervalle conservé
        if self.saved_intervals:
            last = self.saved_intervals[-1]
            if abs(last.x_min - lo) <= 1e-12 and abs(last.x_max - hi) <= 1e-12:
                return last

        saved = SavedInterval(x_min=lo, x_max=hi, color=self.active_interval_color)
        self.saved_intervals.append(saved)
        self.active_interval_color = self._next_interval_color()
        self._update_saved_intervals_badge()
        self._refresh_interval_stats_table()
        if update_plot:
            self._refresh_interval_overlay()
            self.status_bar.showMessage(
                f"Intervalle #{len(self.saved_intervals)} conservé. "
                "Utilisez Ctrl + Glisser pour tracer un nouvel intervalle d'une autre couleur.",
                6000,
            )
        return saved

    def clear_interval(self, *, re_render: bool = True) -> None:
        """Efface l'intervalle sélectionné ainsi que tous les intervalles conservés."""
        self.selected_interval = None
        self.saved_intervals.clear()
        self.active_interval_color = INTERVAL_PALETTE[0]
        self._is_selecting_interval = False
        self.btn_clear_interval.setEnabled(False)
        self.btn_show_interval_popup.setEnabled(False)
        self.interval_dialog.btn_copy_interval.setEnabled(False)
        self.interval_dialog.btn_keep_interval.setEnabled(False)
        self.interval_dialog.lbl_interval_badge.setText("")
        self.interval_dialog.lbl_saved_count.setText("")
        self.interval_dialog.txt_interval_results.clear()
        self.interval_dialog.hide()
        self._refresh_interval_stats_table()
        if re_render:
            self.plot_engine.set_interval_highlight(
                None,
                self.combo_plot_theme.currentText(),  # type: ignore[arg-type]
                saved_intervals=[],
            )
            if any(s.use_interval for s in self.trendline_specs):
                self._update_trendlines_only()
            else:
                self._refresh_trendlines_ui()
                self.canvas.draw()
        else:
            self._refresh_trendlines_ui()

    # --- Gestion des courbes de tendance ---

    def _is_x_zoomed(self) -> bool:
        if not self._last_auto_limits or not self.plot_engine.all_axes:
            return False
        first_key = next(iter(self._last_auto_limits), None)
        if not first_key:
            return False
        cur_xlim = tuple(float(v) for v in self.plot_engine.axes.get_xlim())
        auto_xlim = self._last_auto_limits[first_key][0]
        return self._limits_differ(cur_xlim, auto_xlim)

    @staticmethod
    def _extract_x_unit(slope_suffix: str) -> str:
        s = slope_suffix.strip()
        if s.startswith("/"):
            s = s[1:].strip()
        s = s.strip("[]").strip()
        extracted = extract_unit(s)
        unit = extracted or s
        if unit.lower() in ("heure", "heures"):
            return "h"
        if unit.lower() in ("seconde", "secondes", "sec"):
            return "s"
        return unit

    def _compute_active_trendlines(self) -> list[TrendlineResult]:
        if self.dataset is None or not self.trendline_specs:
            return []
        df = self.dataset.dataframe
        pdt_val = self.spin_pdt_seconds.value()
        x_vals, is_datetime_x, _, slope_suffix = compute_x_series(
            self.dataset,
            x_column=self.combo_x_axis.currentData(),
            x_in_hours=self.chk_x_hours.isChecked(),
            pdt_seconds=pdt_val if pdt_val > 0 else None,
        )
        x_unit = self._extract_x_unit(slope_suffix)
        results: list[TrendlineResult] = []
        for spec in self.trendline_specs:
            if not self.curve_checked.get(spec.channel_name, False):
                continue
            if spec.channel_name not in df.columns:
                continue
            eff_scope: TrendScope = spec.scope
            if eff_scope == "interval" or spec.use_interval:
                x_range = self.selected_interval
                eff_scope = "interval" if x_range is not None else "full"
            elif eff_scope == "visible":
                x_range = spec.fixed_x_range
            else:
                x_range = None
            try:
                res = compute_trendline(
                    channel_name=self._get_display_name(spec.channel_name),
                    x_values=x_vals,
                    y_values=df[spec.channel_name],
                    trend_type=spec.trend_type,
                    degree=spec.degree,
                    window=spec.window,
                    x_range=x_range,
                    is_datetime_x=is_datetime_x,
                    y_axis=self.curve_axes.get(spec.channel_name, "y1"),
                    color=spec.color or self.curve_colors.get(spec.channel_name),
                    scope=eff_scope,
                    x_unit=x_unit,
                )
                results.append(res)
            except ValueError:
                continue
        return results

    def _refresh_trendlines_ui(self) -> None:
        count = len(self.trendline_results)
        self.btn_trendlines.setText(f"Tendances ({count})" if count > 0 else "Tendances")

        channels: list[tuple[str, str]] = []
        if self.dataset is not None:
            checked = [
                (ch.name, self._get_display_name(ch.name))
                for ch in self.dataset.channels
                if ch.is_numeric and not ch.is_time_step and self.curve_checked.get(ch.name, False)
            ]
            unchecked = [
                (ch.name, self._get_display_name(ch.name))
                for ch in self.dataset.channels
                if ch.is_numeric and not ch.is_time_step and not self.curve_checked.get(ch.name, False)
            ]
            channels = checked + unchecked

        self.trendlines_dialog.refresh(
            channels=channels,
            results=self.trendline_results,
            has_interval=self.selected_interval is not None,
            show_equations=self.show_trendline_equations,
        )

    def _update_trendlines_only(self) -> None:
        """Recalcule et redessine les courbes de tendance sans réinitialiser les zooms."""
        self.trendline_results = self._compute_active_trendlines()
        if self.dataset is not None:
            self.plot_engine.update_trendlines(self._collect_settings())
            self.canvas.draw_idle()
        self._refresh_trendlines_ui()

    def _show_trendlines_dialog(self, channel_name: Optional[str] = None) -> None:
        self._refresh_trendlines_ui()
        if channel_name:
            self.trendlines_dialog.select_channel(channel_name)
        self.trendlines_dialog.show()
        self.trendlines_dialog.raise_()
        self.trendlines_dialog.activateWindow()

    def add_trendline(
        self,
        channel_name: str,
        trend_type: TrendType,
        degree: int = 2,
        window: int = 5,
        use_interval: bool = False,
        scope: Optional[TrendScope] = None,
        *,
        show_error: bool = True,
    ) -> Optional[TrendlineResult]:
        """Ajoute une courbe de tendance pour la voie demandée en conservant le zoom."""
        if self.dataset is None or channel_name not in self.dataset.dataframe.columns:
            return None

        eff_scope: TrendScope = scope if scope is not None else ("interval" if use_interval else "full")

        # Si la voie n'était pas encore cochée, on la coche d'abord
        need_full_render = not self.curve_checked.get(channel_name, False)
        pdt_val = self.spin_pdt_seconds.value()
        x_vals, is_datetime_x, _, slope_suffix = compute_x_series(
            self.dataset,
            x_column=self.combo_x_axis.currentData(),
            x_in_hours=self.chk_x_hours.isChecked(),
            pdt_seconds=pdt_val if pdt_val > 0 else None,
        )
        x_unit = self._extract_x_unit(slope_suffix)
        fixed_x_range: Optional[tuple[float, float]] = None
        if eff_scope == "interval":
            x_range = self.selected_interval
            if x_range is None:
                eff_scope = "full"
        elif eff_scope == "visible" and self.plot_engine.all_axes:
            cur_xlim = self.plot_engine.axes.get_xlim()
            fixed_x_range = (min(float(cur_xlim[0]), float(cur_xlim[1])), max(float(cur_xlim[0]), float(cur_xlim[1])))
            x_range = fixed_x_range
        else:
            x_range = None

        try:
            res = compute_trendline(
                channel_name=channel_name,
                x_values=x_vals,
                y_values=self.dataset.dataframe[channel_name],
                trend_type=trend_type,
                degree=degree,
                window=window,
                x_range=x_range,
                is_datetime_x=is_datetime_x,
                y_axis=self.curve_axes.get(channel_name, "y1"),
                color=self.curve_colors.get(channel_name),
                scope=eff_scope,
                x_unit=x_unit,
            )
        except ValueError as exc:
            if show_error:
                QMessageBox.warning(self, "Courbe de tendance impossible", str(exc))
            return None

        new_spec = TrendlineSpec(
            channel_name=channel_name,
            trend_type=trend_type,
            degree=res.degree,
            window=res.window,
            use_interval=(eff_scope == "interval"),
            scope=eff_scope,
            fixed_x_range=fixed_x_range,
        )
        # Évite les doublons exacts
        for existing in self.trendline_specs:
            if (
                existing.channel_name == new_spec.channel_name
                and existing.trend_type == new_spec.trend_type
                and existing.degree == new_spec.degree
                and existing.window == new_spec.window
                and existing.scope == new_spec.scope
                and existing.fixed_x_range == new_spec.fixed_x_range
            ):
                self._update_trendlines_only()
                return res

        self.trendline_specs.append(new_spec)

        if need_full_render:
            self.curve_checked[channel_name] = True
            self._updating_table = True
            for row in range(self.table_channels.rowCount()):
                item = self.table_channels.item(row, 0)
                if item is not None and item.data(Qt.ItemDataRole.UserRole) == channel_name:
                    item.setCheckState(Qt.CheckState.Checked)
                    break
            self._updating_table = False
            self._update_selected_counter()
            self._render_plot()
        else:
            self._update_trendlines_only()

        # Vérifie si la tendance traverse bien la zone Y actuellement zoomée
        out_of_view = False
        target_ax = self.plot_engine.axis_map.get(res.y_axis)
        if target_ax is not None and len(res.y_values) > 0:
            y_lo, y_hi = sorted(float(v) for v in target_ax.get_ylim())
            x_lo, x_hi = sorted(float(v) for v in self.plot_engine.axes.get_xlim())
            try:
                tx = mdates.date2num(res.x_values) if is_datetime_x else np.asarray(res.x_values, dtype=float)
                in_x = (tx >= x_lo) & (tx <= x_hi)
                y_in_x = res.y_values[in_x] if np.any(in_x) else res.y_values
                if np.all(y_in_x < y_lo) or np.all(y_in_x > y_hi):
                    out_of_view = True
            except Exception:
                pass

        r2_msg = f" | R² = {res.r_squared:.4f}" if res.r_squared is not None else ""
        if out_of_view:
            self.status_bar.showMessage(
                f"Tendance « {channel_name} » hors de la zone Y affichée ({res.equation_label}{r2_msg}) — "
                "dézoomez ou choisissez « Zone zoomée visible » dans Tendances.",
                8000,
            )
        else:
            self.status_bar.showMessage(f"Tendance ajoutée sur « {channel_name} » : {res.equation_label}{r2_msg}", 6000)
        return res

    def remove_trendline(self, index: int) -> None:
        if 0 <= index < len(self.trendline_results):
            target = self.trendline_results[index]
            for i, spec in enumerate(self.trendline_specs):
                if (
                    self._get_display_name(spec.channel_name) == target.channel_name
                    and spec.trend_type == target.trend_type
                    and spec.scope == target.scope
                    and (spec.trend_type != "polynomial" or spec.degree == target.degree)
                    and (spec.trend_type != "moving_average" or spec.window == target.window)
                ):
                    self.trendline_specs.pop(i)
                    break
            self._update_trendlines_only()

    def remove_trendlines_for_channel(self, channel_name: str) -> None:
        self.trendline_specs = [s for s in self.trendline_specs if s.channel_name != channel_name]
        self._update_trendlines_only()

    def clear_trendlines(self, *, update_plot: bool = True) -> None:
        self.trendline_specs.clear()
        self.trendline_results.clear()
        if update_plot:
            self._update_trendlines_only()
        else:
            self._refresh_trendlines_ui()

    def set_show_trendline_equations(self, show: bool) -> None:
        self.show_trendline_equations = bool(show)
        self._update_trendlines_only()

    def copy_trendlines_to_clipboard(self) -> None:
        dec_sep = self.dataset.decimal if self.dataset else "."
        report = format_trendline_report(self.trendline_results, decimal_sep=dec_sep)
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(report)
            self.status_bar.showMessage("Tableau des courbes de tendance copié (séparateur ';').", 4000)

    def _update_interval_results(self) -> None:
        """Calcule moyenne, min, max et pente sur l'intervalle pour chaque courbe cochée."""
        if self.dataset is None or self.selected_interval is None:
            self.btn_clear_interval.setEnabled(False)
            self.btn_show_interval_popup.setEnabled(False)
            self.interval_dialog.btn_copy_interval.setEnabled(False)
            return

        low, high = self.selected_interval
        if abs(high - low) <= 1e-15:
            return

        df = self.dataset.dataframe
        pdt_val = self.spin_pdt_seconds.value()
        x_vals, is_datetime_x, x_label_name, slope_suffix = compute_x_series(
            self.dataset,
            x_column=self.combo_x_axis.currentData(),
            x_in_hours=self.chk_x_hours.isChecked(),
            pdt_seconds=pdt_val if pdt_val > 0 else None,
        )

        results: list[IntervalCurveResult] = []
        for ch in self.dataset.channels:
            if not ch.is_numeric or not self.curve_checked.get(ch.name, False):
                continue
            y_vals = df[ch.name].to_numpy(dtype=float)
            results.append(
                compute_interval_stats(
                    channel_name=self._get_display_name(ch.name),
                    x_values=x_vals,
                    y_values=y_vals,
                    x_min=low,
                    x_max=high,
                    is_datetime_x=is_datetime_x,
                )
            )

        if is_datetime_x:
            x_start_str = mdates.num2date(low).strftime("%Y-%m-%d %H:%M:%S")
            x_end_str = mdates.num2date(high).strftime("%Y-%m-%d %H:%M:%S")
        else:
            x_start_str = f"{low:.6g}"
            x_end_str = f"{high:.6g}"

        report = format_interval_report(
            x_label=x_label_name,
            x_start_str=x_start_str,
            x_end_str=x_end_str,
            slope_unit_suffix=slope_suffix,
            results=results,
            decimal_sep=self.dataset.decimal,
        )
        self.interval_dialog.txt_interval_results.setPlainText(report)
        pts_list = sorted({r.point_count for r in results if r.point_count > 0})
        pts_lbl = f" • {pts_list[0]} pts" if len(pts_list) == 1 else ""
        self.interval_dialog.lbl_interval_badge.setText(f"[{x_start_str} - {x_end_str}]{pts_lbl}")
        self.btn_clear_interval.setEnabled(True)
        self.btn_show_interval_popup.setEnabled(True)
        self.interval_dialog.btn_copy_interval.setEnabled(bool(report.strip()))
        self.interval_dialog.btn_keep_interval.setEnabled(True)
        self._update_saved_intervals_badge()
        self._refresh_interval_stats_table()
        if any(s.use_interval for s in self.trendline_specs):
            self._update_trendlines_only()
        else:
            self._refresh_trendlines_ui()

    def copy_interval_to_clipboard(self) -> None:
        """Copie le texte des résultats d'intervalle dans le presse-papiers."""
        text = self.interval_dialog.txt_interval_results.toPlainText().strip()
        if not text:
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
        self.status_bar.showMessage("Résultats de l'intervalle copiés dans le presse-papiers.", 4000)
        self.interval_dialog.btn_copy_interval.setText("Copié !")
        QTimer.singleShot(
            1500,
            lambda: self.interval_dialog.btn_copy_interval.setText("Copier dans le presse-papiers"),
        )

    def _selected_dpi(self) -> int:
        text = self.combo_dpi.currentText().split()[0]
        try:
            return int(text)
        except ValueError:
            return 300

    def _on_export(self, fmt: str) -> None:
        if self.dataset is None:
            return

        filters = {
            "png": "Image PNG haute résolution (*.png)",
            "jpg": "Image JPEG haute qualité (*.jpg *.jpeg)",
            "svg": "Image vectorielle SVG (*.svg)",
        }
        default_stem = self.dataset.file_path.stem + "_courbes"
        default_path = str(self.dataset.file_path.parent / f"{default_stem}.{fmt}")

        out_path, _ = QFileDialog.getSaveFileName(
            self,
            f"Exporter en {fmt.upper()}",
            default_path,
            filters[fmt],
        )
        if not out_path:
            return

        dpi = self._selected_dpi()
        try:
            saved = self.plot_engine.export_figure(out_path, fmt=fmt, dpi=dpi)  # type: ignore[arg-type]
        except Exception as exc:
            QMessageBox.critical(self, "Erreur d'export", f"L'export a échoué :\n{exc}")
            return

        detail = "vectoriel" if fmt == "svg" else f"{dpi} DPI"
        self.status_bar.showMessage(f"Graphique exporté ({fmt.upper()}, {detail}) : {saved}")
        QMessageBox.information(
            self,
            "Export réussi",
            f"Le graphique a été enregistré avec succès :\n{saved}\nFormat : {fmt.upper()} ({detail})",
        )
