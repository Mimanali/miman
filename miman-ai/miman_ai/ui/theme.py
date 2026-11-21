NAVY = "#0B1629"
NAVY_2 = "#12223D"
NAVY_3 = "#1A2F52"
GOLD = "#D4AF37"
GOLD_SOFT = "#E9D08A"
TEXT = "#E7ECF3"
MUTED = "#8C9AB3"
OK = "#4CC38A"
ERR = "#E5615B"

QSS = f"""
* {{ font-family: 'Segoe UI', 'Noto Sans', 'DejaVu Sans', sans-serif; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QWidget#root {{ background: {NAVY}; }}
QFrame#panel {{ background: {NAVY_2}; border: 1px solid {NAVY_3}; border-radius: 10px; }}
QLabel#brand {{ color: {GOLD}; font-size: 15pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#tagline {{ color: {MUTED}; font-size: 8.5pt; }}
QLabel#h {{ color: {GOLD_SOFT}; font-weight: 600; font-size: 9.5pt; text-transform: uppercase; }}
QLabel#muted {{ color: {MUTED}; }}
QPushButton {{ background: {NAVY_3}; border: 1px solid #2A4472; border-radius: 7px; padding: 6px 12px; }}
QPushButton:hover {{ border-color: {GOLD}; }}
QPushButton:disabled {{ color: #5A6780; border-color: #22324F; }}
QPushButton#gold {{ background: {GOLD}; color: {NAVY}; font-weight: 700; border: none; }}
QPushButton#gold:hover {{ background: {GOLD_SOFT}; }}
QPushButton#danger {{ background: #3A1F2A; border-color: {ERR}; }}
QPlainTextEdit, QLineEdit, QComboBox, QDoubleSpinBox, QListWidget, QTableWidget, QTextBrowser {{
    background: {NAVY}; border: 1px solid {NAVY_3}; border-radius: 7px; padding: 4px; selection-background-color: {GOLD}; selection-color: {NAVY}; }}
QPlainTextEdit:focus, QLineEdit:focus {{ border-color: {GOLD}; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 6px 10px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {GOLD}; border-bottom: 2px solid {GOLD}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: {NAVY}; width: 8px; }}
QScrollBar::handle:vertical {{ background: {NAVY_3}; border-radius: 4px; min-height: 30px; }}
QHeaderView::section {{ background: {NAVY_2}; color: {GOLD_SOFT}; border: none; padding: 4px; }}
QFrame#user {{ background: {NAVY_3}; border-radius: 12px; }}
QFrame#bot {{ background: {NAVY_2}; border: 1px solid {NAVY_3}; border-radius: 12px; }}
QFrame#action {{ background: #15233B; border: 1px solid {GOLD}; border-radius: 12px; }}
QProgressBar {{ background: {NAVY}; border: 1px solid {NAVY_3}; border-radius: 5px; text-align: center; height: 14px; }}
QProgressBar::chunk {{ background: {GOLD}; border-radius: 5px; }}
QCheckBox::indicator:checked {{ background: {GOLD}; border: 1px solid {GOLD}; }}
"""
