"""MIMAN AI desktop window (PySide6)."""
from __future__ import annotations

import html
import json
import logging
import os
import sys
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSplitter,
                               QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__
from ..ai.agent import Agent
from ..ai.llm import MODEL_INFO, RECOMMENDED, OllamaManager, gpu_status, suggest_profile
from ..archicad.client import ArchicadClient
from ..archicad.operations import Action, Operations
from ..config import Settings, app_dir
from . import theme

log = logging.getLogger("miman.ui")


# ------------------------------------------------------------------------------------------ background work
class _Sig(QObject):
    done = Signal(object)
    fail = Signal(str)
    progress = Signal(str, int, int)


class Job(QRunnable):
    def __init__(self, fn, *a, **kw):
        super().__init__()
        self.setAutoDelete(False)          # the window keeps the job (and its signals) alive until delivered
        self.fn, self.a, self.kw, self.sig = fn, a, kw, _Sig()

    def run(self):
        try:
            self.sig.done.emit(self.fn(*self.a, **self.kw))
        except Exception as e:
            log.error("job failed: %s", traceback.format_exc())
            self.sig.fail.emit(str(e))


def panel(title: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    f = QFrame(); f.setObjectName("panel")
    v = QVBoxLayout(f); v.setContentsMargins(12, 10, 12, 12); v.setSpacing(8)
    if title:
        h = QLabel(title); h.setObjectName("h"); v.addWidget(h)
    return f, v


# ------------------------------------------------------------------------------------------ chat widgets
class Bubble(QFrame):
    def __init__(self, text: str, who: str):
        super().__init__()
        self.setObjectName("user" if who == "user" else "bot")
        v = QVBoxLayout(self); v.setContentsMargins(14, 10, 14, 10)
        name = QLabel("Vous" if who == "user" else "MIMAN AI"); name.setObjectName("muted")
        body = QLabel(); body.setTextFormat(Qt.RichText); body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        body.setOpenExternalLinks(True)
        safe = html.escape(text).replace("\n", "<br>")
        rtl = any("؀" <= c <= "ۿ" for c in text)
        body.setText(f"<div dir='{'rtl' if rtl else 'ltr'}'>{safe}</div>")
        body.setMinimumWidth(min(520, max(140, 7 * max((len(l) for l in text.splitlines()), default=10))))
        v.addWidget(name); v.addWidget(body)


class ActionCard(QFrame):
    def __init__(self, action: Action, on_run, on_cancel, on_undo):
        super().__init__()
        self.action, self.on_undo = action, on_undo
        self.setObjectName("action")
        v = QVBoxLayout(self); v.setContentsMargins(14, 12, 14, 12)
        t = QLabel(("⚠ " if action.destructive else "◆ ") + action.title)
        t.setStyleSheet(f"color:{theme.GOLD}; font-weight:700;"); t.setWordWrap(True)
        body = QLabel("\n".join("• " + l for l in action.lines[:40])); body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.status = QLabel("Prévisualisation : rien n'est encore modifié dans Archicad."); self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        row = QHBoxLayout()
        self.run_btn = QPushButton("Exécuter dans Archicad"); self.run_btn.setObjectName("danger" if action.destructive else "gold")
        self.cancel_btn = QPushButton("Annuler")
        self.undo_btn = QPushButton("Défaire"); self.undo_btn.hide()
        self.run_btn.clicked.connect(lambda: on_run(self)); self.cancel_btn.clicked.connect(lambda: on_cancel(self))
        self.undo_btn.clicked.connect(lambda: on_undo(self))
        row.addWidget(self.run_btn); row.addWidget(self.cancel_btn); row.addWidget(self.undo_btn); row.addStretch()
        v.addWidget(t); v.addWidget(body); v.addLayout(row); v.addWidget(self.status)

    def set_running(self):
        self.run_btn.setEnabled(False); self.cancel_btn.setEnabled(False)
        self.status.setText("Exécution dans Archicad…")

    def set_done(self):
        a = self.action
        n = len(a.result.get("created", []))
        ok = a.verified
        col = theme.OK if ok else theme.ERR
        self.status.setStyleSheet(f"color:{col};")
        self.status.setText(("✔ Vérifié dans Archicad. " if ok else "✖ Vérification : ") + " ".join(a.verify_notes)
                            + (f"  ({n} élément(s) créé(s))" if n else ""))
        self.run_btn.hide(); self.cancel_btn.hide(); self.undo_btn.show()


class ChatView(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        w = QWidget(); w.setObjectName("root")
        self.v = QVBoxLayout(w); self.v.setSpacing(10); self.v.addStretch()
        self.setWidget(w)

    def add(self, widget: QWidget, align_right=False):
        row = QHBoxLayout()
        widget.setMaximumWidth(760); widget.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        if align_right:
            row.addStretch(); row.addWidget(widget)
        else:
            row.addWidget(widget); row.addStretch()
        self.v.insertLayout(self.v.count() - 1, row)
        QTimer.singleShot(50, lambda: self.verticalScrollBar().setValue(self.verticalScrollBar().maximum()))


# ------------------------------------------------------------------------------------------ main window
class MainWindow(QMainWindow):
    def __init__(self, settings: Settings | None = None):
        super().__init__()
        self.settings = settings or Settings.load()
        self.pool = QThreadPool.globalInstance()
        self._jobs: set = set()
        self.client = ArchicadClient(self.settings.archicad_port)
        self.ops = Operations(self.client, self.settings)
        self.agent = Agent(self.settings, self.client, self.ops)
        self.ollama = OllamaManager(self.settings.llm_base_url.replace("/v1", ""))
        self.transcript: list[dict] = []
        self.session_file = app_dir() / "conversations" / f"{time.strftime('%Y%m%d_%H%M%S')}.json"
        self.session_file.parent.mkdir(exist_ok=True)
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1360, 860)
        self.setAcceptDrops(True)
        self._build()
        self.setStyleSheet(theme.QSS)
        self.apply_window_flags()
        QTimer.singleShot(200, self.connect_archicad)
        QTimer.singleShot(400, self.refresh_models)
        self.timer = QTimer(self); self.timer.timeout.connect(self.heartbeat); self.timer.start(5000)
        self.bot("Bonjour ! Je suis MIMAN AI. Je lis vos plans, PDF et photos, je réponds à vos questions et je modifie "
                 "votre projet Archicad, toujours avec un aperçu à confirmer.\n"
                 "Exemples : « Crée 4 murs en rectangle 10 × 8 m, épaisseur 25 cm, hauteur 3 m », "
                 "« Zid lia hauteur dyal les murs l 3.20 m », « حلل ليا هاد البلان », « Combien de fenêtres au 1er étage ? »")

    # ------------------------------------------------------------------ layout
    def _build(self):
        root = QWidget(); root.setObjectName("root"); self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(12, 10, 12, 10)
        head = QHBoxLayout()
        b = QLabel("MIMAN AI"); b.setObjectName("brand")
        tg = QLabel("Your Intelligent Architectural Design Assistant"); tg.setObjectName("tagline")
        head.addWidget(b); head.addWidget(tg); head.addStretch()
        self.compact_btn = QPushButton("Mode compact"); self.compact_btn.setCheckable(True)
        self.compact_btn.setChecked(self.settings.compact_mode); self.compact_btn.toggled.connect(self.set_compact)
        self.top_btn = QPushButton("Toujours au premier plan"); self.top_btn.setCheckable(True)
        self.top_btn.setChecked(self.settings.always_on_top); self.top_btn.toggled.connect(self.set_on_top)
        head.addWidget(self.compact_btn); head.addWidget(self.top_btn)
        outer.addLayout(head)

        split = QSplitter(Qt.Horizontal); outer.addWidget(split, 1)
        # LEFT
        self.left = QTabWidget(); self.left.setMinimumWidth(270)
        self.left.addTab(self._tab_conversations(), "Chats")
        self.left.addTab(self._tab_files(), "Fichiers")
        self.left.addTab(self._tab_models(), "Modèles")
        self.left.addTab(self._tab_settings(), "Réglages")
        # CENTER
        center = QWidget(); cv = QVBoxLayout(center); cv.setContentsMargins(6, 0, 6, 0)
        self.chat = ChatView(); cv.addWidget(self.chat, 1)
        bottom, bl = panel()
        self.input = QPlainTextEdit(); self.input.setPlaceholderText(
            "Écrivez en darija, arabe, français ou anglais… (Entrée pour envoyer, Maj+Entrée pour une nouvelle ligne)")
        self.input.setFixedHeight(78); self.input.installEventFilter(self)
        row = QHBoxLayout()
        up = QPushButton("＋ Fichier / image / PDF"); up.clicked.connect(self.upload)
        self.send_btn = QPushButton("Envoyer"); self.send_btn.setObjectName("gold"); self.send_btn.clicked.connect(self.send)
        self.busy = QLabel(""); self.busy.setObjectName("muted")
        row.addWidget(up); row.addWidget(self.busy, 1); row.addWidget(self.send_btn)
        bl.addWidget(self.input); bl.addLayout(row)
        cv.addWidget(bottom)
        # RIGHT
        self.right = QWidget(); rv = QVBoxLayout(self.right); rv.setContentsMargins(0, 0, 0, 0)
        p, v = panel("Archicad")
        self.ac_status = QLabel("● Non connecté"); self.ac_status.setStyleSheet(f"color:{theme.ERR}; font-weight:600;")
        self.ac_info = QLabel("—"); self.ac_info.setObjectName("muted"); self.ac_info.setWordWrap(True)
        cb = QPushButton("Connecter / actualiser"); cb.clicked.connect(self.connect_archicad)
        v.addWidget(self.ac_status); v.addWidget(self.ac_info); v.addWidget(cb)
        self.stories = QTableWidget(0, 3); self.stories.setHorizontalHeaderLabels(["#", "Niveau", "Cote (m)"])
        self.stories.verticalHeader().hide(); self.stories.setMaximumHeight(150); self.stories.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.stories)
        rv.addWidget(p)
        p, v = panel("Sélection")
        self.sel = QLabel("—"); self.sel.setWordWrap(True); self.sel.setObjectName("muted")
        sb = QPushButton("Lire la sélection"); sb.clicked.connect(self.read_selection)
        v.addWidget(self.sel); v.addWidget(sb); rv.addWidget(p)
        p, v = panel("Exécutions")
        self.hist = QListWidget(); v.addWidget(self.hist)
        rv.addWidget(p, 1)
        p, v = panel("Modèle IA")
        self.model_status = QLabel("—"); self.model_status.setObjectName("muted"); self.model_status.setWordWrap(True)
        v.addWidget(self.model_status); rv.addWidget(p)
        self.right.setMinimumWidth(280)
        split.addWidget(self.left); split.addWidget(center); split.addWidget(self.right)
        split.setSizes([290, 760, 310])
        QShortcut(QKeySequence("Ctrl+O"), self, self.upload)
        self.set_compact(self.settings.compact_mode)

    def _tab_conversations(self):
        w = QWidget(); v = QVBoxLayout(w)
        self.convs = QListWidget()
        for f in sorted((app_dir() / "conversations").glob("*.json"), reverse=True)[:100]:
            it = QListWidgetItem(f.stem.replace("_", " ")); it.setData(Qt.UserRole, str(f)); self.convs.addItem(it)
        self.convs.itemDoubleClicked.connect(self.open_conversation)
        nb = QPushButton("Nouvelle conversation"); nb.clicked.connect(self.new_conversation)
        v.addWidget(nb); v.addWidget(self.convs)
        return w

    def _tab_files(self):
        w = QWidget(); v = QVBoxLayout(w)
        self.files = QListWidget()
        ub = QPushButton("Ajouter des fichiers…"); ub.clicked.connect(self.upload)
        hint = QLabel("PDF, JPG, PNG, TIFF, DOCX, TXT, DXF, IFC. Glissez-déposez aussi sur la fenêtre.")
        hint.setObjectName("muted"); hint.setWordWrap(True)
        v.addWidget(ub); v.addWidget(hint); v.addWidget(self.files)
        return w

    def _tab_models(self):
        w = QWidget(); v = QVBoxLayout(w)
        self.gpu = QLabel("—"); self.gpu.setWordWrap(True); self.gpu.setObjectName("muted")
        v.addWidget(self.gpu)
        self.model_list = QListWidget(); v.addWidget(self.model_list, 1)
        row = QHBoxLayout()
        b1 = QPushButton("Utiliser pour le chat"); b1.clicked.connect(lambda: self.use_model("chat"))
        b2 = QPushButton("Pour la vision"); b2.clicked.connect(lambda: self.use_model("vision"))
        row.addWidget(b1); row.addWidget(b2); v.addLayout(row)
        row = QHBoxLayout()
        b3 = QPushButton("Charger"); b3.clicked.connect(lambda: self.model_cmd("load"))
        b4 = QPushButton("Décharger (libère la VRAM)"); b4.clicked.connect(lambda: self.model_cmd("unload"))
        b5 = QPushButton("Supprimer"); b5.clicked.connect(lambda: self.model_cmd("delete"))
        row.addWidget(b3); row.addWidget(b4); row.addWidget(b5); v.addLayout(row)
        h = QLabel("Télécharger (gratuit, local)"); h.setObjectName("h"); v.addWidget(h)
        self.pull_combo = QComboBox()
        for prof in RECOMMENDED.values():
            for k in ("chat", "vision"):
                if self.pull_combo.findText(prof[k]) < 0:
                    self.pull_combo.addItem(prof[k])
        self.pull_combo.setEditable(True)
        pb = QPushButton("Télécharger"); pb.clicked.connect(self.pull_model)
        self.pull_bar = QProgressBar(); self.pull_bar.hide()
        v.addWidget(self.pull_combo); v.addWidget(pb); v.addWidget(self.pull_bar)
        self.model_hint = QLabel(""); self.model_hint.setObjectName("muted"); self.model_hint.setWordWrap(True)
        rb = QPushButton("Actualiser"); rb.clicked.connect(self.refresh_models)
        v.addWidget(self.model_hint); v.addWidget(rb)
        return w

    def _tab_settings(self):
        w = QWidget(); f = QFormLayout(w)
        s = self.settings
        self.s_url = QLineEdit(s.llm_base_url); self.s_chat = QLineEdit(s.chat_model); self.s_vis = QLineEdit(s.vision_model)
        self.s_wall = QDoubleSpinBox(); self.s_wall.setRange(1, 20); self.s_wall.setSingleStep(0.05); self.s_wall.setValue(s.default_wall_height); self.s_wall.setSuffix(" m")
        self.s_slab = QDoubleSpinBox(); self.s_slab.setRange(0.05, 2); self.s_slab.setSingleStep(0.01); self.s_slab.setValue(s.default_slab_thickness); self.s_slab.setSuffix(" m")
        self.s_backup = QCheckBox("Enregistrer le projet avant chaque modification"); self.s_backup.setChecked(s.backup_before_changes)
        f.addRow("Serveur IA local", self.s_url); f.addRow("Modèle chat", self.s_chat); f.addRow("Modèle vision", self.s_vis)
        f.addRow("Hauteur murs", self.s_wall); f.addRow("Épaisseur dalle", self.s_slab); f.addRow(self.s_backup)
        sb = QPushButton("Enregistrer"); sb.setObjectName("gold"); sb.clicked.connect(self.save_settings); f.addRow(sb)
        lg = QPushButton("Ouvrir les journaux"); lg.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(app_dir() / "logs"))))
        f.addRow(lg)
        return w

    # ------------------------------------------------------------------ helpers
    def run(self, fn, done, fail=None, *a, **kw):
        j = Job(fn, *a, **kw)
        self._jobs.add(j)
        j.sig.done.connect(done)
        j.sig.fail.connect(fail or (lambda e: self.bot("Erreur : " + e)))
        j.sig.done.connect(lambda *_: self._jobs.discard(j))
        j.sig.fail.connect(lambda *_: self._jobs.discard(j))
        self.pool.start(j)
        return j

    def bot(self, text, files=()):
        self.chat.add(Bubble(text, "bot"))
        for f in files:
            lb = QLabel(f"<a href='{QUrl.fromLocalFile(str(f)).toString()}' style='color:{theme.GOLD}'>📎 {Path(f).name}</a>")
            lb.setOpenExternalLinks(True); self.chat.add(lb)
        self._save_transcript("assistant", text)

    def _save_transcript(self, role, text):
        self.transcript.append({"role": role, "text": text, "t": time.time()})
        try:
            self.session_file.write_text(json.dumps(self.transcript, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass

    def eventFilter(self, obj, ev):
        if obj is self.input and ev.type() == ev.Type.KeyPress and ev.key() in (Qt.Key_Return, Qt.Key_Enter) \
                and not ev.modifiers() & Qt.ShiftModifier:
            self.send(); return True
        return super().eventFilter(obj, ev)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.add_file(u.toLocalFile())

    # ------------------------------------------------------------------ Archicad
    def connect_archicad(self):
        def done(info):
            self.ac_status.setText("● Connecté"); self.ac_status.setStyleSheet(f"color:{theme.OK}; font-weight:600;")
            tap = f"Tapir {info.tapir_version}" if info.tapir_version else "⚠ Tapir non installé (lecture seule)"
            self.ac_info.setText(f"Archicad {info.archicad_version} (build {info.build}) · port {info.port}\n"
                                 f"Projet : {info.project_name or 'sans titre'}\n{tap}")
            self.refresh_stories()

        def fail(e):
            self.ac_status.setText("● Non connecté"); self.ac_status.setStyleSheet(f"color:{theme.ERR}; font-weight:600;")
            self.ac_info.setText(e)
        self.run(self.client.connect, done, fail)

    def refresh_stories(self):
        def done(st):
            self.stories.setRowCount(0)
            for s in st["stories"]:
                r = self.stories.rowCount(); self.stories.insertRow(r)
                for c, val in enumerate((s["index"], s.get("name", ""), f"{s['level']:+.2f}")):
                    self.stories.setItem(r, c, QTableWidgetItem(str(val)))
        self.run(self.client.stories, done, lambda e: None)

    def heartbeat(self):
        if self.client.info:
            self.run(self.client.is_alive, lambda ok: ok or (self.ac_status.setText("● Connexion perdue : reconnexion…"),
                                                             self.connect_archicad()), lambda e: None)

    def read_selection(self):
        from ..ai.tools import t_get_selection
        def done(r):
            if not r["count"]:
                self.sel.setText("Aucun élément sélectionné dans Archicad."); return
            lines = [f"{r['count']} élément(s) sélectionné(s)"]
            for e in r["elements"][:12]:
                dims = ", ".join(f"{k} {v:.2f}" for k, v in e.items() if isinstance(v, (int, float)) and k != "storey")
                lines.append(f"• {e['type']} (niveau {e['storey']}) {dims}")
            self.sel.setText("\n".join(lines))
        self.run(lambda: t_get_selection(self.agent.ctx), done, lambda e: self.sel.setText(e))

    # ------------------------------------------------------------------ chat
    def send(self):
        text = self.input.toPlainText().strip()
        if not text:
            return
        self.input.clear()
        self.chat.add(Bubble(text, "user"), align_right=True)
        self._save_transcript("user", text)
        self.send_btn.setEnabled(False); self.busy.setText("MIMAN AI réfléchit… (modèle local)")
        t0 = time.time()

        def done(turn):
            self.send_btn.setEnabled(True); self.busy.setText(f"{time.time() - t0:.1f} s")
            if turn.text:
                self.bot(turn.text, turn.files)
            for a in turn.actions:
                self.chat.add(ActionCard(a, self.execute_action, self.cancel_action, self.undo_action))

        def fail(e):
            self.send_btn.setEnabled(True); self.busy.setText(""); self.bot("Erreur : " + e)
        self.run(self.agent.ask, done, fail, text)

    def execute_action(self, card: ActionCard):
        a = card.action
        if a.destructive and QMessageBox.question(self, APP_NAME, f"{a.title}\n\nCette opération supprime des éléments. Continuer ?") != QMessageBox.Yes:
            return
        card.set_running()

        def done(_):
            card.set_done()
            it = QListWidgetItem(("✔ " if a.verified else "✖ ") + time.strftime("%H:%M ") + a.title)
            it.setData(Qt.UserRole, a.id); self.hist.insertItem(0, it)
            self.refresh_stories()

        def fail(e):
            card.status.setText("Erreur Archicad : " + e); card.status.setStyleSheet(f"color:{theme.ERR}")
            card.run_btn.setEnabled(True); card.cancel_btn.setEnabled(True)
        self.run(self.ops.execute, done, fail, a)

    def cancel_action(self, card: ActionCard):
        card.status.setText("Annulé : rien n'a été modifié."); card.run_btn.hide(); card.cancel_btn.hide()

    def undo_action(self, card: ActionCard):
        def done(msg):
            card.status.setText(msg); card.undo_btn.setEnabled(False)
            self.hist.insertItem(0, "↶ " + time.strftime("%H:%M ") + card.action.title)
        self.run(self.ops.undo, done, None, card.action)

    def upload(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Ajouter des fichiers", "",
                                                "Plans et documents (*.pdf *.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp *.docx *.txt *.dxf *.ifc)")
        for f in files:
            self.add_file(f)

    def add_file(self, path):
        self.busy.setText(f"Lecture de {Path(path).name}…")

        def done(desc):
            self.busy.setText("")
            self.files.addItem(desc)
            self.bot(f"Fichier ajouté : {desc}\nVous pouvez me poser des questions dessus, ou demander : "
                     f"« Dessine ce plan dans Archicad » (je vous demanderai une cote de référence si l'échelle n'est pas lisible).")
        self.run(self.agent.add_file, done, None, path)

    def new_conversation(self):
        self.agent.history.clear(); self.transcript = []
        self.session_file = app_dir() / "conversations" / f"{time.strftime('%Y%m%d_%H%M%S')}.json"
        while self.chat.v.count() > 1:
            it = self.chat.v.takeAt(0)
            if it.layout():
                while it.layout().count():
                    w = it.layout().takeAt(0).widget()
                    if w: w.deleteLater()
        self.bot("Nouvelle conversation.")

    def open_conversation(self, item):
        try:
            data = json.loads(Path(item.data(Qt.UserRole)).read_text(encoding="utf-8"))
        except Exception as e:
            return QMessageBox.warning(self, APP_NAME, str(e))
        self.bot(f"— Conversation du {item.text()} —")
        for m in data:
            self.chat.add(Bubble(m["text"], "user" if m["role"] == "user" else "bot"), align_right=m["role"] == "user")

    # ------------------------------------------------------------------ models
    def refresh_models(self):
        g = gpu_status()
        if g.get("gpu"):
            self.gpu.setText(f"GPU : {g['gpu']} · VRAM {g['vram_used_mb']}/{g['vram_total_mb']} Mo"
                             + (f" · RAM {g.get('ram_used_gb')}/{g.get('ram_total_gb')} Go" if "ram_total_gb" in g else ""))
        else:
            self.gpu.setText("Pas de GPU NVIDIA détecté : les modèles tourneront sur le CPU (plus lent)."
                             + (f" RAM {g.get('ram_used_gb')}/{g.get('ram_total_gb')} Go" if "ram_total_gb" in g else ""))
        prof = RECOMMENDED[suggest_profile()]
        self.model_hint.setText(f"Profil conseillé pour ce PC : chat « {prof['chat']} », vision « {prof['vision']} ». {prof['note']}.")

        def done(res):
            models, loaded = res
            self.model_list.clear()
            names = {m["name"]: m for m in loaded}
            for m in models:
                tag = []
                if m["name"] == self.settings.chat_model: tag.append("chat")
                if m["name"] == self.settings.vision_model: tag.append("vision")
                if m["name"] in names: tag.append(f"chargé {names[m['name']]['vram_gb']} Go VRAM")
                it = QListWidgetItem(f"{m['name']}  ·  {m['size_gb']} Go {m['quant']}" + (f"  [{', '.join(tag)}]" if tag else ""))
                it.setData(Qt.UserRole, m["name"]); it.setToolTip(MODEL_INFO.get(m["name"], ""))
                self.model_list.addItem(it)
            self.model_status.setText(f"Chat : {self.settings.chat_model}\nVision : {self.settings.vision_model}\n"
                                      + (f"En mémoire : {', '.join(names)}" if names else "Aucun modèle chargé"))

        def fail(e):
            self.model_list.clear()
            msg = ("Ollama n'est pas lancé." if self.ollama.installed() else
                   "Ollama n'est pas installé : téléchargez-le gratuitement sur ollama.com/download, puis « Actualiser ».")
            self.model_list.addItem(msg)
            self.model_status.setText(f"Serveur IA local : {self.settings.llm_base_url}\n{msg}")
            if self.ollama.installed() and not getattr(self, "_tried_start", False):
                self._tried_start = True; self.ollama.start_server(); QTimer.singleShot(3000, self.refresh_models)
        self.run(lambda: (self.ollama.models(), self.ollama.loaded()), done, fail)

    def _selected_model(self):
        it = self.model_list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def use_model(self, role):
        m = self._selected_model()
        if not m:
            return
        setattr(self.settings, "chat_model" if role == "chat" else "vision_model", m)
        self.settings.save(); self.refresh_models()

    def model_cmd(self, cmd):
        m = self._selected_model()
        if not m:
            return
        if cmd == "delete" and QMessageBox.question(self, APP_NAME, f"Supprimer {m} du disque ?") != QMessageBox.Yes:
            return
        self.busy.setText(f"{cmd} {m}…")
        self.run(getattr(self.ollama, cmd), lambda _: (self.busy.setText(""), self.refresh_models()), None, m)

    def pull_model(self):
        name = self.pull_combo.currentText().strip()
        if not name:
            return
        self.pull_bar.show(); self.pull_bar.setValue(0)
        j = Job(self.ollama.pull, name, lambda st, d, t: j.sig.progress.emit(st, d, t))
        self._jobs.add(j)
        j.sig.progress.connect(lambda st, d, t: (self.pull_bar.setMaximum(max(t, 1)), self.pull_bar.setValue(d),
                                                 self.pull_bar.setFormat(f"{st} %p%")))
        j.sig.done.connect(lambda _: (self.pull_bar.hide(), self.bot(f"Modèle {name} téléchargé."), self.refresh_models()))
        j.sig.fail.connect(lambda e: (self.pull_bar.hide(), self.bot("Téléchargement impossible : " + e)))
        self.pool.start(j)

    def save_settings(self):
        s = self.settings
        s.llm_base_url, s.chat_model, s.vision_model = self.s_url.text().strip(), self.s_chat.text().strip(), self.s_vis.text().strip()
        s.default_wall_height, s.default_slab_thickness = self.s_wall.value(), self.s_slab.value()
        s.backup_before_changes = self.s_backup.isChecked()
        s.save()
        self.agent.llm.base = s.llm_base_url.rstrip("/")
        self.bot("Réglages enregistrés.")

    # ------------------------------------------------------------------ window modes
    def set_compact(self, on):
        self.left.setVisible(not on); self.right.setVisible(not on)
        self.settings.compact_mode = on; self.settings.save()
        if on:
            self.resize(520, self.height())

    def set_on_top(self, on):
        self.settings.always_on_top = on; self.settings.save(); self.apply_window_flags(); self.show()

    def apply_window_flags(self):
        self.setWindowFlag(Qt.WindowStaysOnTopHint, self.settings.always_on_top)


def main():
    from ..config import setup_logging
    setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("MIMAN AI")
    icon = Path(__file__).parent / "miman.ico"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    w = MainWindow(); w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
