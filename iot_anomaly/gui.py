"""Masaüstü arayüzü (PySide6)."""

import sys
import threading
from collections import deque

import pyqtgraph as pg
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QFormLayout, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QPushButton, QSpinBox,
    QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import settings as cfg
from .detector import Detector, ResultLogger
from .learning import Learner
from .mqtt_source import MqttSource
from .rules import describe
from .training import train_from_csv

HISTORY = 600      # grafikte cihaz başına tutulan ölçüm
MAX_EVENTS = 500   # tabloda tutulan uyarı

BG, PANEL, BORDER = "#12161c", "#1a2028", "#2a323d"
TEXT, MUTED = "#e6eaf0", "#93a0b0"
TEMP, HUM, GOOD, WARN, BAD = "#f2a65a", "#5ab0f2", "#4cc38a", "#e5b84b", "#ff6369"

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 13px; }}
QFrame#panel {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; }}
QFrame#panel QLabel, QFrame#panel QCheckBox {{ background: transparent; }}
QLabel#title {{ font-size: 18px; font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#value {{ font-size: 26px; font-weight: 600; }}
QPushButton {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 6px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {MUTED}; }}
QPushButton:focus {{ border-color: {HUM}; }}
QPushButton:disabled {{ color: #5b6675; }}
QPushButton#primary {{ background: #2f6fb0; border-color: #2f6fb0; }}
QPushButton#primary:hover {{ background: #3a7fc4; }}
QPushButton#primary:disabled {{ background: {PANEL}; border-color: {BORDER}; }}
QLineEdit, QSpinBox, QComboBox {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 6px; padding: 6px 8px; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {HUM}; }}
QTableWidget {{ background: {PANEL}; border: none; gridline-color: {BORDER}; }}
QHeaderView::section {{ background: {PANEL}; color: {MUTED}; border: none; border-bottom: 1px solid {BORDER}; padding: 6px; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {MUTED}; border-radius: 4px; background: {BG}; }}
QCheckBox::indicator:checked {{ background: {HUM}; border-color: {HUM}; }}
QCheckBox::indicator:disabled {{ border-color: {BORDER}; }}
QCheckBox:disabled {{ color: #5b6675; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 28px; margin: 1px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
"""


class Bridge(QObject):
    """Arka plan iş parçacıklarından arayüze güvenli geçiş. İlk değer, oturum numarasıdır."""
    reading = Signal(int, object)
    status = Signal(int, str, str)
    trained = Signal(int, str)


class ConnectPage(QWidget):
    """Açılış ekranı: MQTT bağlantı bilgileri."""

    def __init__(self, on_connect):
        super().__init__()
        self.host = QLineEdit(placeholderText="örn. 192.168.1.10 veya broker.ornek.com")
        self.port = QSpinBox(minimum=1, maximum=65535, value=1883)
        self.tls = QCheckBox("Güvenli bağlantı (TLS), genelde port 8883")
        self.user = QLineEdit(placeholderText="gerekmiyorsa boş bırak")
        self.password = QLineEdit(echoMode=QLineEdit.EchoMode.Password, placeholderText="gerekmiyorsa boş bırak")
        self.topics = QLineEdit(placeholderText="örn. zigbee2mqtt/sera_1")
        self.message = QLabel(wordWrap=True)
        self.button = QPushButton("Bağlan", objectName="primary", clicked=on_connect)
        self.inputs = (self.host, self.port, self.tls, self.user, self.password, self.topics)
        for field in (self.host, self.user, self.password, self.topics):
            field.returnPressed.connect(self.button.click)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setVerticalSpacing(12)
        form.setHorizontalSpacing(16)
        for label, widget in (("Sunucu adresi", self.host), ("Port", self.port), ("", self.tls),
                              ("Kullanıcı adı", self.user), ("Parola", self.password), ("Sensör yayını (topic)", self.topics)):
            form.addRow(label, widget)

        panel = QFrame(objectName="panel")
        panel.setFixedWidth(540)
        box = QVBoxLayout(panel)
        box.setContentsMargins(28, 26, 28, 26)
        box.setSpacing(16)
        box.addWidget(QLabel("Sensörüne bağlan", objectName="title"))
        box.addWidget(QLabel("Sensörünün MQTT bilgilerini gir. Uygulama sıcaklık ve nemi izler, "
                             "bir sorun olduğunda seni uyarır.", objectName="muted", wordWrap=True))
        box.addLayout(form)
        box.addWidget(QLabel("Bu bilgileri sensörünü kuran kişiden veya sensör programından alabilirsin. "
                             "Birden fazla yayını virgülle ayır. Bilgiler yalnızca bu bilgisayarda saklanır.", objectName="muted", wordWrap=True))
        box.addWidget(self.message)
        box.addWidget(self.button)
        layout = QVBoxLayout(self)
        layout.addWidget(panel, alignment=Qt.AlignmentFlag.AlignCenter)
        self.show_message("")

    def load(self, settings):
        self.host.setText(settings.host)
        self.port.setValue(settings.port)
        self.tls.setChecked(settings.tls)
        self.user.setText(settings.username)
        self.password.setText(settings.password)
        self.topics.setText(", ".join(settings.topics))

    def value(self):
        return cfg.Settings(self.host.text().strip(), self.port.value(), self.user.text().strip(),
                            self.password.text(), cfg.split_topics(self.topics.text()), self.tls.isChecked())

    def show_message(self, text, color=BAD):
        self.message.setText(text)
        self.message.setStyleSheet(f"color: {color};")
        self.message.setVisible(bool(text))

    def set_busy(self, busy):
        for widget in self.inputs:
            widget.setEnabled(not busy)
        self.button.setText("Vazgeç" if busy else "Bağlan")


class Card(QFrame):
    def __init__(self, title, color=TEXT):
        super().__init__(objectName="panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(2)
        self.value = QLabel("–", objectName="value", styleSheet=f"color: {color};")
        layout.addWidget(QLabel(title, objectName="muted"))
        layout.addWidget(self.value)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(cfg.APP_NAME)
        self.resize(1180, 800)
        self.session = 0            # eski oturumdan geç gelen sinyalleri ayırt eder
        self.source = self.logger = self.learner = None
        self.connected = False      # bu oturumda en az bir kez bağlanıldı mı
        self.detector = Detector()
        self.training = False
        self.bridge = Bridge()
        self.bridge.reading.connect(self.on_reading)
        self.bridge.status.connect(self.on_status)
        self.bridge.trained.connect(self.on_trained)
        self.watchdog = QTimer(self, interval=5000, timeout=self.check_timeouts)
        self.build_ui()
        self.reset_view()
        self.connect_page.load(cfg.load_settings())

    # --- Arayüz ---

    def build_ui(self):
        self.status = QLabel()
        self.disconnect_btn = QPushButton("Bağlantıyı kes", clicked=self.stop)
        top = QHBoxLayout()
        top.addWidget(QLabel(cfg.APP_NAME, objectName="title"))
        top.addSpacing(12)
        top.addWidget(self.status)
        top.addStretch()
        top.addWidget(self.disconnect_btn)

        self.device = QComboBox(minimumWidth=240)
        self.device.currentTextChanged.connect(self.refresh_device)
        device_row = QHBoxLayout()
        device_row.addWidget(QLabel("Sensör", objectName="muted"))
        device_row.addWidget(self.device)
        device_row.addStretch()

        self.cards = {
            "temperature": Card("Sıcaklık", TEMP), "humidity": Card("Nem", HUM),
            "linkquality": Card("Sinyal gücü"), "anomalies": Card("Uyarı (tüm sensörler)"),
        }
        cards = QGridLayout()
        cards.setSpacing(12)
        for i, card in enumerate(self.cards.values()):
            cards.addWidget(card, 0, i)
            cards.setColumnStretch(i, 1)

        self.temp_plot, self.temp_line, self.temp_marks = self.make_plot("Sıcaklık (°C)", TEMP)
        self.hum_plot, self.hum_line, self.hum_marks = self.make_plot("Nem (%)", HUM)
        self.hum_plot.setXLink(self.temp_plot)
        charts = QFrame(objectName="panel")
        chart_layout = QVBoxLayout(charts)
        chart_layout.setContentsMargins(12, 12, 12, 8)
        for title, plot in (("Sıcaklık (°C)", self.temp_plot), ("Nem (%)", self.hum_plot)):
            chart_layout.addWidget(QLabel(title, objectName="muted"))
            chart_layout.addWidget(plot, 1)
        chart_layout.addWidget(QLabel(f"<span style='color:{BAD}'>●</span> uyarı", objectName="muted"))

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Saat", "Sensör", "Sıcaklık", "Nem", "Ne oldu?"])
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft)
        self.table.setColumnWidth(1, 170)
        events = QFrame(objectName="panel")
        events_layout = QVBoxLayout(events)
        events_layout.setContentsMargins(12, 12, 12, 12)
        events_layout.addWidget(QLabel("Son uyarılar", objectName="muted"))
        events_layout.addWidget(self.table)

        self.learning_label = QLabel(objectName="muted")

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        layout.addLayout(top)
        layout.addLayout(device_row)
        layout.addLayout(cards)
        layout.addWidget(charts, 3)
        layout.addWidget(events, 2)
        layout.addWidget(self.learning_label)
        self.monitor_page = root
        self.connect_page = ConnectPage(self.toggle_connect)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.connect_page)
        self.pages.addWidget(self.monitor_page)
        self.setCentralWidget(self.pages)

    def make_plot(self, name, color):
        plot = pg.PlotWidget(background=PANEL, axisItems={"bottom": pg.DateAxisItem()})
        plot.setAccessibleName(name)
        plot.showGrid(y=True, alpha=0.15)
        plot.setMenuEnabled(False)
        plot.hideButtons()
        plot.setMouseEnabled(x=False, y=False)
        plot.getAxis("left").setWidth(44)
        for side in ("left", "bottom"):
            plot.getAxis(side).setPen(BORDER)
            plot.getAxis(side).setTextPen(MUTED)
        line = plot.plot(pen=pg.mkPen(color, width=2), connect="finite")
        marks = pg.ScatterPlotItem(size=10, brush=BAD, pen=pg.mkPen(PANEL, width=2))
        plot.addItem(marks)
        return plot, line, marks

    def set_status(self, text, color):
        self.status.setText(f"<span style='color:{color}'>●</span> {text}")

    def reset_view(self):
        self.history = {}
        self.anomaly_count = 0
        self.device.clear()
        self.table.setRowCount(0)
        self.refresh_device()

    # --- Bağlantı ---

    def toggle_connect(self):
        if self.source:
            self.stop()
            return
        settings = self.connect_page.value()
        if settings.problem():
            self.connect_page.show_message(settings.problem())
            return
        self.session += 1
        session = self.session
        self.connected = False
        try:
            cfg.save_settings(settings)
            self.logger = ResultLogger(cfg.ANOMALY_LOG, cfg.NORMAL_LOG)
            self.learner = Learner(cfg.sensor_dir(settings))
            self.source = MqttSource(
                settings,
                lambda r: self.bridge.reading.emit(session, r),
                lambda state, text: self.bridge.status.emit(session, state, text),
            )
            self.source.start()
        except (OSError, ValueError) as e:
            self.stop()
            self.connect_page.show_message(f"Bağlanılamadı: {e}")
            return
        self.reset_view()
        self.detector = Detector(self.learner.model)
        self.training = False
        self.refresh_learning()
        self.connect_page.set_busy(True)
        self.connect_page.show_message("Bağlanıyor…", WARN)

    def stop(self):
        self.session += 1
        self.watchdog.stop()
        if self.source:
            self.source.stop()
        self.source = self.logger = self.learner = None
        self.connected = False
        self.connect_page.set_busy(False)
        self.connect_page.show_message("")
        self.pages.setCurrentWidget(self.connect_page)

    def on_status(self, session, state, text):
        if session != self.session:
            return
        if state == "connected":
            if not self.connected:
                self.connected = True
                self.watchdog.start()
                self.pages.setCurrentWidget(self.monitor_page)
            self.set_status("Bağlı" if self.history else "Bağlı, sıcaklık veya nem ölçümü bekleniyor…",
                            GOOD if self.history else WARN)
        elif self.connected:
            self.set_status("Bağlantı koptu, yeniden deneniyor…", WARN)
        else:  # ilk bağlantı kurulamadı: bilgileri düzeltebilmesi için ekranda kal
            self.stop()
            self.connect_page.show_message(
                text if state == "error" else f"{text}. Adresi, portu ve güvenli bağlantı seçimini kontrol et.")

    # --- Veri akışı ---

    def on_reading(self, session, reading):
        if session != self.session:
            return
        if not self.history:
            self.set_status("Bağlı", GOOD)
        result = self.detector.process(reading)
        # Belirgin hatalar "normal" olarak öğrenilmesin
        if self.learner and not set(result.reasons) - {"model"}:
            try:
                if self.learner.add(reading) and not self.training:
                    self.learn()
            except OSError as e:
                self.learner = None
                self.set_status(f"Ölçümler kaydedilemiyor: {e.strerror}", BAD)
            self.refresh_learning()
        self.record(result)

    def check_timeouts(self):
        for result in self.detector.check_timeouts():
            self.record(result)

    def record(self, result):
        if self.logger:
            try:
                self.logger.write(result)
            except OSError as e:
                self.logger = None
                self.set_status(f"Kayıt dosyası yazılamadı: {e.strerror}", BAD)
        self.history.setdefault(result.device, deque(maxlen=HISTORY)).append(result)
        if result.anomaly:
            self.anomaly_count += 1
            self.add_event(result)
        if self.device.findText(result.device) < 0:
            self.device.addItem(result.device)
        if self.device.currentText() == result.device:
            self.refresh_device()
        else:
            self.refresh_count()

    def add_event(self, result):
        self.table.insertRow(0)
        cells = [result.ts.astimezone().strftime("%H:%M:%S"), result.device,
                 self.fmt(result.values.get("temperature"), " °C"),
                 self.fmt(result.values.get("humidity"), " %"), describe(result.reasons)]
        for col, text in enumerate(cells):
            self.table.setItem(0, col, QTableWidgetItem(text))
        self.table.setRowCount(min(self.table.rowCount(), MAX_EVENTS))

    @staticmethod
    def fmt(value, unit="", digits=1):
        return "–" if value is None else f"{value:.{digits}f}{unit}"

    def refresh_count(self):
        label = self.cards["anomalies"].value
        label.setText(str(self.anomaly_count))
        label.setStyleSheet(f"color: {BAD if self.anomaly_count else TEXT};")

    def refresh_device(self, *_):
        history = self.history.get(self.device.currentText(), ())
        last = next((r.values for r in reversed(history) if r.values), {})
        self.cards["temperature"].value.setText(self.fmt(last.get("temperature"), " °C"))
        self.cards["humidity"].value.setText(self.fmt(last.get("humidity"), " %"))
        self.cards["linkquality"].value.setText(self.fmt(last.get("linkquality"), digits=0))
        self.refresh_count()
        for plot in (self.temp_plot, self.hum_plot):  # veri yokken anlamsız eksen gösterme
            for side in ("left", "bottom"):
                plot.getAxis(side).setStyle(showValues=bool(history))
        for name, line, marks in (("temperature", self.temp_line, self.temp_marks),
                                  ("humidity", self.hum_line, self.hum_marks)):
            points = [(r.ts.timestamp(), r.values[name], r.anomaly) for r in history
                      if r.values.get(name) is not None]
            line.setData([p[0] for p in points], [p[1] for p in points])
            bad = [p for p in points if p[2]]
            marks.setData([p[0] for p in bad], [p[1] for p in bad])

    # --- Otomatik öğrenme ---

    def refresh_learning(self):
        if not self.learner:
            text = ""
        elif self.learner.model:
            text = "Sensörünün normal değerlerini öğrendi, kullandıkça daha iyi tanır."
        else:
            text = (f"Sensörünü tanıyor: %{self.learner.progress}. "
                    "Bu sırada yalnızca belirgin sorunlarda uyarır.")
        self.learning_label.setText(text)

    def learn(self):
        self.training = True
        session, learner = self.session, self.learner

        def work():
            try:
                train_from_csv(learner.csv_path, learner.model_path)
                error = ""
            except Exception as e:  # arka plandaki hata uygulamayı durdurmamalı
                error = str(e) or type(e).__name__
            self.bridge.trained.emit(session, error)

        threading.Thread(target=work, daemon=True).start()

    def on_trained(self, session, error):
        if session != self.session or not self.learner:
            return
        self.training = False
        if error:
            self.learner.failed()  # biraz daha ölçümle yeniden dener
            print(f"Öğrenme ertelendi: {error}", file=sys.stderr)
        else:
            self.learner.trained()
            self.detector.model = self.learner.model  # sensör geçmişi korunur
        self.refresh_learning()

    def closeEvent(self, event):
        self.stop()
        super().closeEvent(event)


def create_app():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(cfg.APP_NAME)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    pg.setConfigOptions(antialias=True)
    return app


def main():
    app = create_app()
    window = MainWindow()
    window.show()
    return app.exec()
