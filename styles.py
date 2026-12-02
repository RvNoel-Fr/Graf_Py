"""Feuilles de style QSS modernes (mode clair et mode sombre) pour Graf_Py."""

LIGHT_QSS = """
QMainWindow, QWidget {
    background-color: #F1F5F9;
    color: #0F172A;
    font-family: "Segoe UI", "Inter", Arial, sans-serif;
    font-size: 10pt;
}

QFrame#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
}

QLabel#AppTitle {
    font-size: 14pt;
    font-weight: 700;
    color: #0F172A;
}

QLabel#AppSubtitle {
    font-size: 9pt;
    color: #64748B;
}

QFrame.Card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

QLabel.SectionTitle {
    font-size: 10.5pt;
    font-weight: 700;
    color: #1E293B;
}

QLabel.MutedLabel {
    color: #64748B;
    font-size: 9pt;
}

QPushButton {
    background-color: #F8FAFC;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    padding: 6px 12px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #E2E8F0;
    border-color: #94A3B8;
}

QPushButton:pressed {
    background-color: #CBD5E1;
}

QPushButton:checked {
    background-color: #DBEAFE;
    color: #1D4ED8;
    border: 1.5px solid #2563EB;
}

QPushButton:disabled {
    color: #94A3B8;
    background-color: #F8FAFC;
    border-color: #E2E8F0;
}

QPushButton#PrimaryBtn {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
}

QPushButton#PrimaryBtn:hover {
    background-color: #1D4ED8;
}

QPushButton#ExportBtn {
    background-color: #0F766E;
    color: #FFFFFF;
    border: 1px solid #0D9488;
}

QPushButton#ExportBtn:hover {
    background-color: #0D9488;
}

QPushButton#ExportBtn:disabled {
    background-color: #94A3B8;
    border-color: #94A3B8;
    color: #F8FAFC;
}

QLineEdit, QComboBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 8px;
    min-height: 22px;
}

QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus {
    border: 1.5px solid #2563EB;
}

QPlainTextEdit {
    background-color: #F8FAFC;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    padding: 6px 8px;
    font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
    font-size: 9.5pt;
}

QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    gridline-color: #F1F5F9;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
}

QHeaderView::section {
    background-color: #F8FAFC;
    color: #334155;
    font-weight: 700;
    font-size: 9pt;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #E2E8F0;
    border-right: 1px solid #F1F5F9;
}

QTabWidget::pane {
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    background-color: #FFFFFF;
}

QTabBar::tab {
    background-color: #E2E8F0;
    color: #475569;
    padding: 7px 16px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #2563EB;
    border: 1px solid #E2E8F0;
    border-bottom: 1px solid #FFFFFF;
}

QStatusBar {
    background-color: #FFFFFF;
    border-top: 1px solid #E2E8F0;
    color: #475569;
    font-size: 9pt;
}

QSplitter::handle {
    background-color: #CBD5E1;
    width: 3px;
}
"""

DARK_QSS = """
QMainWindow, QWidget {
    background-color: #0B1120;
    color: #E2E8F0;
    font-family: "Segoe UI", "Inter", Arial, sans-serif;
    font-size: 10pt;
}

QFrame#TopBar {
    background-color: #111827;
    border-bottom: 1px solid #1F2937;
}

QLabel#AppTitle {
    font-size: 14pt;
    font-weight: 700;
    color: #F8FAFC;
}

QLabel#AppSubtitle {
    font-size: 9pt;
    color: #94A3B8;
}

QFrame.Card {
    background-color: #111827;
    border: 1px solid #1F2937;
    border-radius: 10px;
}

QLabel.SectionTitle {
    font-size: 10.5pt;
    font-weight: 700;
    color: #F1F5F9;
}

QLabel.MutedLabel {
    color: #94A3B8;
    font-size: 9pt;
}

QPushButton {
    background-color: #1E293B;
    color: #E2E8F0;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 6px 12px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #334155;
    border-color: #475569;
}

QPushButton:checked {
    background-color: #1E3A8A;
    color: #93C5FD;
    border: 1.5px solid #3B82F6;
}

QPushButton:disabled {
    color: #64748B;
    background-color: #111827;
    border-color: #1F2937;
}

QPushButton#PrimaryBtn {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #3B82F6;
}

QPushButton#PrimaryBtn:hover {
    background-color: #1D4ED8;
}

QPushButton#ExportBtn {
    background-color: #0D9488;
    color: #FFFFFF;
    border: 1px solid #14B8A6;
}

QPushButton#ExportBtn:hover {
    background-color: #0F766E;
}

QPushButton#ExportBtn:disabled {
    background-color: #1E293B;
    border-color: #334155;
    color: #64748B;
}

QLineEdit, QComboBox, QDoubleSpinBox {
    background-color: #0F172A;
    color: #F1F5F9;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 5px 8px;
    min-height: 22px;
}

QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus {
    border: 1.5px solid #3B82F6;
}

QPlainTextEdit {
    background-color: #0F172A;
    color: #E2E8F0;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 6px 8px;
    font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
    font-size: 9.5pt;
}

QTableWidget {
    background-color: #0F172A;
    alternate-background-color: #131C31;
    border: 1px solid #1F2937;
    border-radius: 8px;
    gridline-color: #1E293B;
    selection-background-color: #1E3A8A;
    selection-color: #F8FAFC;
}

QHeaderView::section {
    background-color: #111827;
    color: #CBD5E1;
    font-weight: 700;
    font-size: 9pt;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #1F2937;
    border-right: 1px solid #1E293B;
}

QTabWidget::pane {
    border: 1px solid #1F2937;
    border-radius: 10px;
    background-color: #111827;
}

QTabBar::tab {
    background-color: #1E293B;
    color: #94A3B8;
    padding: 7px 16px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #111827;
    color: #60A5FA;
    border: 1px solid #1F2937;
    border-bottom: 1px solid #111827;
}

QStatusBar {
    background-color: #111827;
    border-top: 1px solid #1F2937;
    color: #94A3B8;
    font-size: 9pt;
}

QSplitter::handle {
    background-color: #334155;
    width: 3px;
}
"""
