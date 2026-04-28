import math
import time

from PySide6.QtCore import Qt, QPointF, QRectF, QSize, QEvent
from PySide6.QtGui import QColor, QPainter, QPen, QFontMetrics
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
    QSizePolicy,
    QSlider,
)

from ui import styles
from ui.view_state import ViewState


class Led(QWidget):
    def __init__(self, label: str, color_on: QColor):
        super().__init__()
        self._on = False
        self.label = label
        self.color_on = color_on
        self.color_off = styles.LED_OFF

        self.dot = QFrame()
        self.text = QLabel(label)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(self.dot)
        row.addWidget(self.text)
        row.addStretch(1)
        self.setLayout(row)

        self.set_sizes(dot_px=10, font_px=12)
        self.set_on(False)

    def set_sizes(self, dot_px: int, font_px: int):
        dot_px = max(6, dot_px)
        self.dot.setFixedSize(dot_px, dot_px)
        self.dot.setStyleSheet(self._dot_style(self._on, dot_px))
        self.text.setStyleSheet(
            f"color:{styles.TEXT}; font-size:{max(10, font_px)}px; font-weight:700;"
        )

    def _dot_style(self, on: bool, dot_px: int) -> str:
        color = self.color_on if on else self.color_off
        radius = max(1, dot_px // 2)
        return (
            f"background-color: rgb({color.red()},{color.green()},{color.blue()});"
            f"border-radius: {radius}px;"
            "border: 1px solid #0f0f0f;"
        )

    def set_on(self, on: bool):
        self._on = on
        dot_px = self.dot.width() if self.dot.width() > 0 else 10
        self.dot.setStyleSheet(self._dot_style(on, dot_px))


class MembraneButton(QPushButton):
    def __init__(self, text: str):
        super().__init__(text)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumHeight(34)
        self.setStyleSheet(self._css(12))

    def _css(self, font_px: int) -> str:
        return f"""
            QPushButton {{
                background-color: #2f2f2f;
                color: #f0f0f0;
                border: 1px solid #0f0f0f;
                border-radius: 8px;
                padding: 10px 14px;
                font-weight: 800;
                font-size: {font_px}px;
            }}
            QPushButton:pressed {{
                background-color: #444444;
            }}
            QPushButton:disabled {{
                background-color: #222222;
                color: #777777;
                border: 1px solid #111111;
            }}
            QPushButton:checked {{
                background-color: #4a4a4a;
            }}
        """

    def set_sizes(self, height_px: int, font_px: int):
        self.setMinimumHeight(max(28, height_px))
        self.setStyleSheet(self._css(max(10, font_px)))


class PowerToggle(QPushButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._w = 44
        self._h = 56
        self._pen_w = 2
        self.setFixedSize(self._w, self._h)
        self.setStyleSheet("""
            QPushButton {
                background-color: #2f2f2f;
                border: 1px solid #0f0f0f;
                border-radius: 10px;
            }
            QPushButton:checked {
                background-color: #3b3b3b;
            }
        """)

    def set_sizes(self, w: int, h: int, pen_w: int):
        self._w = max(34, w)
        self._h = max(44, h)
        self._pen_w = max(1, pen_w)
        self.setFixedSize(self._w, self._h)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        pen = QPen(QColor(styles.TEXT))
        pen.setWidth(self._pen_w)
        painter.setPen(pen)

        painter.drawLine(QPointF(w * 0.5, h * 0.18), QPointF(w * 0.5, h * 0.52))
        radius = min(w, h) * 0.22
        painter.drawEllipse(QPointF(w * 0.5, h * 0.70), radius, radius)


class DisplayCard(QFrame):
    def __init__(self, title: str):
        super().__init__()
        self.setObjectName("displayCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.title = QLabel(title)
        self.value = QLabel("---")

        self.value.setAlignment(Qt.AlignCenter)
        self.title.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        layout = QVBoxLayout()
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.addWidget(self.title)
        layout.addWidget(self.value, 1)
        self.setLayout(layout)

        self.set_sizes(title_px=14, value_px=40)

    def set_sizes(self, title_px: int, value_px: int):
        self.title.setStyleSheet(
            f"color:{styles.TEXT}; font-weight:900; font-size:{max(12, title_px)}px;"
        )
        self.value.setStyleSheet(
            f"background-color:{styles.DISPLAY_BG}; color:#dcdcdc; border:1px solid #0a0a0a; "
            f"border-radius:10px; font-weight:900; font-size:{max(20, value_px)}px; padding:14px;"
        )

    def set_title(self, title: str):
        self.title.setText(title)

    def set_value(self, value: str):
        self.value.setText(value)

    def set_off(self):
        self.value.setText("---")


class EmergencyStopButton(QPushButton):
    def __init__(self):
        super().__init__()
        self._latched = False
        self._min_w = 280
        self._min_h = 140
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumSize(self._min_w, self._min_h)

        self._h_target = self._min_h
        self._title_px = 18
        self._sub_px = 13

    def sizeHint(self) -> QSize:
        return QSize(max(self._min_w, 320), max(self._min_h, self._h_target))

    def set_latched(self, latched: bool):
        self._latched = bool(latched)
        self.update()

    def set_sizes(self, scale: float):
        self._h_target = int(styles.clamp(140 * scale * 1.15, 130, 220))
        self._min_w = int(styles.clamp(280 * scale * 1.10, 260, 520))
        self.setMinimumHeight(self._h_target)
        self.setMinimumWidth(self._min_w)
        self._title_px = int(styles.clamp(18 * scale, 14, 26))
        self._sub_px = int(styles.clamp(13 * scale, 11, 18))
        self.updateGeometry()
        self.update()

    @staticmethod
    def _fit_font(
        painter: QPainter,
        text: str,
        rect: QRectF,
        start_px: int,
        min_px: int,
        bold: bool,
    ):
        px = start_px
        while True:
            font = painter.font()
            font.setBold(bold)
            font.setPointSize(px)
            metrics = QFontMetrics(font)
            if metrics.horizontalAdvance(text) <= rect.width() or px <= min_px:
                return font
            px -= 1

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        painter.setPen(QPen(QColor("#0f0f0f"), 1))
        painter.setBrush(QColor(45, 45, 45))
        painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 14, 14)

        pad = max(10, int(min(w, h) * 0.06))
        cx = pad + (h * 0.42)
        cy = h * 0.52
        base_r = h * 0.30
        cap_rx = base_r * 1.05
        cap_ry = base_r * 0.85

        if cx + base_r * 1.35 > w * 0.45:
            cx = w * 0.20

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 80))
        painter.drawEllipse(QPointF(cx + 2, cy + 3), base_r * 1.10, base_r * 1.10)

        painter.setBrush(QColor(235, 200, 40))
        painter.drawEllipse(QPointF(cx, cy), base_r * 1.10, base_r * 1.10)
        painter.setBrush(QColor(190, 160, 30))
        painter.drawEllipse(QPointF(cx, cy), base_r * 0.75, base_r * 0.75)

        painter.setBrush(QColor(0, 0, 0, 90))
        painter.drawEllipse(QPointF(cx + 2, cy + 2), cap_rx * 1.02, cap_ry * 1.02)

        painter.setBrush(QColor(210, 40, 40))
        painter.drawEllipse(QPointF(cx, cy - base_r * 0.10), cap_rx, cap_ry)

        painter.setBrush(QColor(255, 255, 255, 40))
        painter.drawEllipse(
            QPointF(cx - cap_rx * 0.25, cy - cap_ry * 0.55),
            cap_rx * 0.45,
            cap_ry * 0.30,
        )

        if self._latched:
            pen = QPen(QColor(255, 90, 90))
            pen.setWidth(max(3, int(h * 0.04)))
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QPointF(cx, cy), base_r * 1.22, base_r * 1.22)
            painter.setPen(Qt.NoPen)

        right_x = min(cx + base_r * 1.55, w * 0.55)
        text_w = max(10.0, w - right_x - pad)

        title = "EMERGENCY STOP"
        subtitle = "PULL TO RELEASE" if self._latched else "PUSH"

        title_rect = QRectF(right_x, h * 0.16, text_w, h * 0.30)
        subtitle_rect = QRectF(right_x, h * 0.52, text_w, h * 0.28)

        painter.setPen(QColor(styles.TEXT))
        title_font = self._fit_font(painter, title, title_rect, self._title_px, 11, True)
        painter.setFont(title_font)
        painter.drawText(title_rect, Qt.AlignLeft | Qt.AlignVCenter, title)

        subtitle_color = QColor(255, 120, 120) if self._latched else QColor(220, 220, 220)
        painter.setPen(subtitle_color)
        subtitle_font = self._fit_font(
            painter, subtitle, subtitle_rect, self._sub_px, 9, True
        )
        painter.setFont(subtitle_font)
        painter.drawText(subtitle_rect, Qt.AlignLeft | Qt.AlignVCenter, subtitle)


class RotaryKnob(QWidget):
    def __init__(self):
        super().__init__()
        self._dragging = False
        self._moved = False
        self._press_pos = None
        self._last_angle = None
        self._angle = 0.0

        self._size = 90
        self._pen_w = 3
        self.setFixedSize(self._size, self._size)

        self._last_step_ts = 0.0
        self._fast_mult = 50
        self._fast_dt = 0.020

        self.on_rotate = None
        self.on_push = None

        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)

    def set_callbacks(self, on_rotate, on_push):
        self.on_rotate = on_rotate
        self.on_push = on_push

    def set_sizes(self, size_px: int, pen_w: int):
        self._size = max(60, size_px)
        self._pen_w = max(2, pen_w)
        self.setFixedSize(self._size, self._size)
        self.update()

    def rotate_visual(self, steps: int):
        self._angle += steps * 0.12
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)

        painter.setPen(QPen(QColor("#0f0f0f"), self._pen_w))
        painter.setBrush(QColor("#3a3a3a"))
        painter.drawEllipse(rect)

        inset = self.width() * 0.12
        inner = rect.adjusted(inset, inset, -inset, -inset)
        painter.setPen(QPen(QColor("#1a1a1a"), max(1, self._pen_w // 2)))
        painter.setBrush(QColor("#2d2d2d"))
        painter.drawEllipse(inner)

        cx, cy = self.width() / 2.0, self.height() / 2.0
        radius = self.width() * 0.38
        x2 = cx + radius * math.cos(self._angle - math.pi / 2)
        y2 = cy + radius * math.sin(self._angle - math.pi / 2)

        painter.setPen(QPen(QColor(styles.TEXT), max(2, self._pen_w)))
        painter.drawLine(QPointF(cx, cy), QPointF(x2, y2))

    def _pos_to_angle(self, pos) -> float:
        cx, cy = self.width() / 2.0, self.height() / 2.0
        dx, dy = pos.x() - cx, pos.y() - cy
        return math.atan2(dy, dx)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._moved = False
            self._press_pos = event.position()
            self._last_angle = self._pos_to_angle(event.position())
            event.accept()

    def mouseMoveEvent(self, event):
        if not self._dragging:
            return

        if self._press_pos is not None:
            dx = event.position().x() - self._press_pos.x()
            dy = event.position().y() - self._press_pos.y()
            if (dx * dx + dy * dy) > 25:
                self._moved = True

        if not self._moved:
            return

        angle = self._pos_to_angle(event.position())
        if self._last_angle is None:
            self._last_angle = angle
            return

        delta = angle - self._last_angle
        while delta > math.pi:
            delta -= 2 * math.pi
        while delta < -math.pi:
            delta += 2 * math.pi

        step_rad = 0.12
        steps = int(delta / step_rad)

        if steps != 0:
            self._angle += steps * step_rad
            self._last_angle = angle

            now = time.time()
            dt = now - self._last_step_ts if self._last_step_ts > 0 else 999.0
            self._last_step_ts = now

            mult = self._fast_mult if dt < self._fast_dt else 1

            if self.on_rotate is not None:
                self.on_rotate(steps, mult)

            self.update()
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if not self._moved and self.on_push is not None:
                self.on_push()

            self._dragging = False
            self._press_pos = None
            self._last_angle = None
            event.accept()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()

        if delta == 0:
            return

        steps = 1 if delta > 0 else -1
        mult = self._fast_mult if event.modifiers() & Qt.ShiftModifier else 1

        if self.on_rotate is not None:
            self.on_rotate(steps, mult)

        self.rotate_visual(steps)
        event.accept()


class MainWindow(QWidget):
    def __init__(self, show_onscreen_controls: bool = True):
        super().__init__()
        self.show_onscreen_controls = show_onscreen_controls
        self.controller = None

        self.setWindowTitle("Svejserundbord – UI")
        self.setMinimumSize(styles.WINDOW_MIN_W, styles.WINDOW_MIN_H)
        self.setFocusPolicy(Qt.StrongFocus)

        self._build_ui()
        self._apply_style()
        self._apply_scaling()

        self._install_encoder_event_filter(self)

    def _install_encoder_event_filter(self, widget):
        widget.installEventFilter(self)

        for child in widget.findChildren(QWidget):
            child.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Wheel:
            self._handle_encoder_wheel(event)
            return True

        if event.type() == QEvent.KeyPress:
            if self._handle_encoder_key(event):
                return True

        return super().eventFilter(obj, event)

    def _handle_encoder_wheel(self, event):
        delta = event.angleDelta().y()

        if delta == 0:
            return

        steps = 1 if delta > 0 else -1
        mult = 50 if event.modifiers() & Qt.ShiftModifier else 1

        if self.controller is not None:
            self.controller.handle_knob_steps(steps, mult)

        if self.knob is not None:
            self.knob.rotate_visual(steps)

        event.accept()

    def _handle_encoder_key(self, event) -> bool:
        key_text = event.text().lower()

        if self.controller is None:
            return False

        if key_text == "c":
            self.controller.handle_knob_push()
            event.accept()
            return True

        if key_text == "r":
            self.controller.handle_zero_clicked()
            event.accept()
            return True

        return False

    def _wrap_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("wrapPanel")
        panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        return panel

    def _build_ui(self):
        root = QVBoxLayout()
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(16)

        status_group = QFrame()
        status_group.setObjectName("statusGroup")
        status_group_layout = QHBoxLayout()
        status_group_layout.setContentsMargins(12, 8, 12, 8)
        status_group_layout.setSpacing(18)

        self.led_ready = Led("Ready", QColor(220, 180, 20))
        self.led_run = Led("Drift", QColor(40, 200, 60))
        status_group_layout.addWidget(self.led_ready)
        status_group_layout.addWidget(self.led_run)
        status_group.setLayout(status_group_layout)

        top.addStretch(1)
        top.addWidget(status_group, alignment=Qt.AlignHCenter)
        top.addStretch(1)

        if self.show_onscreen_controls:
            power_col = QVBoxLayout()
            power_col.setSpacing(4)
            self.lbl_power = QLabel("POWER")
            self.power_toggle = PowerToggle()
            power_col.addWidget(self.lbl_power, alignment=Qt.AlignHCenter)
            power_col.addWidget(self.power_toggle, alignment=Qt.AlignHCenter)
            top.addLayout(power_col)
        else:
            self.lbl_power = None
            self.power_toggle = None

        root.addLayout(top)

        self.banner = QLabel("")
        self.banner.setAlignment(Qt.AlignCenter)
        self.banner.setWordWrap(True)
        self.banner.setVisible(False)
        self.banner.setObjectName("feedbackBanner")
        root.addWidget(self.banner)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)

        rpm_panel = self._wrap_panel()
        rpm_layout = QVBoxLayout()
        rpm_layout.setContentsMargins(12, 12, 12, 12)
        rpm_layout.setSpacing(10)

        rpm_head = QHBoxLayout()
        self.led_rpm_calc = Led("Calculated", QColor(60, 160, 255))
        rpm_head.addWidget(self.led_rpm_calc)
        rpm_head.addStretch(1)
        rpm_layout.addLayout(rpm_head)

        self.display_rpm = DisplayCard("RPM")
        rpm_layout.addWidget(self.display_rpm, 1)
        rpm_panel.setLayout(rpm_layout)

        param_panel = self._wrap_panel()
        param_layout = QVBoxLayout()
        param_layout.setContentsMargins(12, 12, 12, 12)
        param_layout.setSpacing(10)

        param_head = QHBoxLayout()
        self.led_param_calc = Led("Calculated", QColor(60, 160, 255))
        param_head.addWidget(self.led_param_calc)
        param_head.addStretch(1)
        param_layout.addLayout(param_head)

        self.display_param = DisplayCard("Diameter [mm]")
        param_layout.addWidget(self.display_param, 1)

        focus_row = QHBoxLayout()
        focus_row.setSpacing(16)
        self.led_edit_rpm = Led("EDIT RPM", QColor(40, 200, 60))
        self.led_edit_d = Led("EDIT D", QColor(40, 200, 60))
        self.led_edit_v = Led("EDIT V", QColor(40, 200, 60))
        focus_row.addWidget(self.led_edit_rpm)
        focus_row.addWidget(self.led_edit_d)
        focus_row.addWidget(self.led_edit_v)
        focus_row.addStretch(1)
        param_layout.addLayout(focus_row)

        param_panel.setLayout(param_layout)

        angle_panel = self._wrap_panel()
        angle_layout = QVBoxLayout()
        angle_layout.setContentsMargins(12, 12, 12, 12)
        angle_layout.setSpacing(10)

        self.display_angle = DisplayCard("ANGLE")
        angle_layout.addWidget(self.display_angle, 1)

        dir_cluster = QHBoxLayout()
        dir_cluster.setSpacing(12)

        cwccw = QVBoxLayout()
        cwccw.setSpacing(8)
        self.led_cw = Led("CW", QColor(40, 200, 60))
        self.led_ccw = Led("CCW", QColor(40, 200, 60))
        cwccw.addWidget(self.led_cw)
        cwccw.addWidget(self.led_ccw)

        dir_cluster.addLayout(cwccw)

        if self.show_onscreen_controls:
            dir_box = QVBoxLayout()
            dir_box.setSpacing(6)
            self.lbl_dir = QLabel("DIRECTION")
            self.btn_dir = MembraneButton("DIRECTION")
            dir_box.addWidget(self.lbl_dir)
            dir_box.addWidget(self.btn_dir)

            dir_cluster.addLayout(dir_box, 1)

            self.btn_zero = MembraneButton("ZERO")
            angle_layout.addLayout(dir_cluster)
            angle_layout.addWidget(self.btn_zero)
        else:
            self.lbl_dir = QLabel("DIRECTION")
            self.btn_dir = None
            dir_cluster.addWidget(self.lbl_dir)
            dir_cluster.addStretch(1)
            angle_layout.addLayout(dir_cluster)
            self.btn_zero = None

        angle_panel.setLayout(angle_layout)

        grid.addWidget(rpm_panel, 0, 0)
        grid.addWidget(param_panel, 1, 0)
        grid.addWidget(angle_panel, 0, 1, 2, 1)

        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)
        root.addLayout(grid, 1)

        if self.show_onscreen_controls:
            controls = self._wrap_panel()
            controls_layout = QHBoxLayout()
            controls_layout.setContentsMargins(12, 12, 12, 12)
            controls_layout.setSpacing(16)

            enc_col = QVBoxLayout()
            enc_col.setSpacing(10)
            self.lbl_enc = QLabel("ENCODER (SELECT / ADJUST)")
            enc_col.addWidget(self.lbl_enc)

            self.knob = RotaryKnob()
            enc_col.addWidget(self.knob, alignment=Qt.AlignHCenter)

            self.lbl_push_next = QLabel("PUSH FOR NEXT")
            self.lbl_push_next.setAlignment(Qt.AlignHCenter)
            enc_col.addWidget(self.lbl_push_next)

            controls_layout.addLayout(enc_col)

            pedal_col = QVBoxLayout()
            pedal_col.setSpacing(10)

            self.lbl_pedal = QLabel("PEDAL (VIPPE) – 0% ... 100%")
            pedal_col.addWidget(self.lbl_pedal)

            self.pedal_slider = QSlider(Qt.Horizontal)
            self.pedal_slider.setRange(0, 100)
            self.pedal_slider.setValue(0)
            pedal_col.addWidget(self.pedal_slider)

            pedal_bottom = QHBoxLayout()
            pedal_bottom.setSpacing(10)

            self.lbl_pedal_val = QLabel("0%")
            pedal_bottom.addWidget(self.lbl_pedal_val)

            self.btn_heel = MembraneButton("HEEL (SINGLE=RUN / DOUBLE=DIR)")
            self.btn_heel.setCheckable(True)
            pedal_bottom.addWidget(self.btn_heel, 1)

            pedal_col.addLayout(pedal_bottom)
            controls_layout.addLayout(pedal_col, 3)

            estop_col = QVBoxLayout()
            estop_col.setSpacing(8)

            estop_row = QHBoxLayout()
            estop_row.setSpacing(10)

            self.led_estop = Led("EMERGENCY STOP", QColor(220, 40, 40))
            self.btn_estop = EmergencyStopButton()

            estop_row.addWidget(self.led_estop)
            estop_row.addWidget(self.btn_estop, 1)

            estop_col.addLayout(estop_row)
            controls_layout.addLayout(estop_col)

            controls_layout.addStretch(1)
            controls.setLayout(controls_layout)
            root.addWidget(controls)
        else:
            self.lbl_enc = None
            self.knob = None
            self.lbl_push_next = None
            self.lbl_pedal = None
            self.pedal_slider = None
            self.lbl_pedal_val = None
            self.btn_heel = None
            self.led_estop = Led("EMERGENCY STOP", QColor(220, 40, 40))
            self.btn_estop = None

        self.info_bar = QLabel("")
        self.info_bar.setStyleSheet(
            f"color:#bdbdbd; font-size:12px; padding:2px 4px;"
        )
        root.addWidget(self.info_bar)

        self.action_bar = QLabel("")
        self.action_bar.setStyleSheet(
            "color:#d9f1ff; font-size:12px; padding:2px 4px; font-weight:700;"
        )
        root.addWidget(self.action_bar)

        self.status_bar = QLabel("Status")
        self.status_bar.setStyleSheet(
            f"color:{styles.TEXT}; font-size:12px; padding:4px;"
        )
        root.addWidget(self.status_bar)

        self.setLayout(root)

    def _apply_style(self):
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {styles.DARK_BG};
                font-family: Segoe UI, Arial;
            }}
            QFrame#wrapPanel {{
                background-color: {styles.PANEL_BG};
                border: 1px solid {styles.BORDER};
                border-radius: 14px;
            }}
            QFrame#displayCard {{
                background-color: #242424;
                border: 1px solid #101010;
                border-radius: 14px;
            }}
            QFrame#statusGroup {{
                background-color: #262626;
                border: 1px solid #101010;
                border-radius: 14px;
            }}
            QLabel#feedbackBanner {{
                border-radius: 10px;
                padding: 10px 14px;
                font-weight: 900;
            }}
            QSlider::groove:horizontal {{
                background: #3a3a3a;
                height: 10px;
                border-radius: 5px;
            }}
            QSlider::handle:horizontal {{
                background: #cfcfcf;
                width: 18px;
                margin: -6px 0;
                border-radius: 9px;
            }}
        """)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_scaling()

    def _apply_scaling(self):
        w = max(styles.WINDOW_MIN_W, self.width())
        h = max(styles.WINDOW_MIN_H, self.height())
        scale = min(w / 1200.0, h / 700.0)
        scale = styles.clamp(scale, 0.80, 1.45)

        title_px = int(14 * scale)
        value_px = int(44 * scale)
        angle_px = int(40 * scale)

        self.display_rpm.set_sizes(title_px=title_px, value_px=value_px)
        self.display_param.set_sizes(title_px=title_px, value_px=value_px)
        self.display_angle.set_sizes(title_px=title_px, value_px=angle_px)

        led_dot = int(10 * scale)
        led_font = int(12 * scale)
        for led in [
            self.led_ready,
            self.led_run,
            self.led_estop,
            self.led_rpm_calc,
            self.led_param_calc,
            self.led_edit_rpm,
            self.led_edit_d,
            self.led_edit_v,
            self.led_cw,
            self.led_ccw,
        ]:
            led.set_sizes(dot_px=led_dot, font_px=led_font)

        btn_h = int(40 * scale)
        btn_font = int(12 * scale)
        for button in [self.btn_zero, self.btn_dir, self.btn_heel]:
            if button is not None:
                button.set_sizes(height_px=btn_h, font_px=btn_font)

        if self.knob is not None:
            self.knob.set_sizes(
                size_px=int(96 * scale),
                pen_w=max(2, int(3 * scale)),
            )

        if self.power_toggle is not None:
            self.power_toggle.set_sizes(
                w=int(46 * scale),
                h=int(58 * scale),
                pen_w=max(1, int(2 * scale)),
            )

        if self.btn_estop is not None:
            self.btn_estop.set_sizes(scale=scale)

        base_lbl = max(10, int(11 * scale))
        for lbl in [
            self.lbl_power,
            self.lbl_enc,
            self.lbl_dir,
            self.lbl_pedal,
            self.lbl_push_next,
        ]:
            if lbl is not None:
                lbl.setStyleSheet(
                    f"color:{styles.TEXT}; font-weight:900; font-size:{base_lbl}px;"
                )

        warning_px = max(11, int(13 * scale))
        self.banner.setStyleSheet(
            f"""
            QLabel#feedbackBanner {{
                border-radius: 10px;
                padding: 10px 14px;
                font-weight: 900;
                font-size: {warning_px}px;
            }}
            """
        )

    def _set_banner_style(self, level: str):
        if level == "ALARM":
            self.banner.setStyleSheet("""
                QLabel#feedbackBanner {
                    background-color: #5a1f1f;
                    color: #ffd6d6;
                    border: 1px solid #a33a3a;
                    border-radius: 10px;
                    padding: 10px 14px;
                    font-weight: 900;
                }
            """)
            return

        if level == "WARNING":
            self.banner.setStyleSheet("""
                QLabel#feedbackBanner {
                    background-color: #5a4a1f;
                    color: #fff1c9;
                    border: 1px solid #b9962f;
                    border-radius: 10px;
                    padding: 10px 14px;
                    font-weight: 900;
                }
            """)
            return

        self.banner.setStyleSheet("""
            QLabel#feedbackBanner {
                background-color: #22384a;
                color: #d9f1ff;
                border: 1px solid #3e6a86;
                border-radius: 10px;
                padding: 10px 14px;
                font-weight: 900;
            }
        """)

    def connect_controller(self, controller):
        self.controller = controller

        if self.power_toggle is not None:
            self.power_toggle.toggled.connect(controller.handle_power_toggled)

        if self.btn_dir is not None:
            self.btn_dir.clicked.connect(controller.handle_direction_clicked)

        if self.btn_zero is not None:
            self.btn_zero.clicked.connect(controller.handle_zero_clicked)

        if self.btn_heel is not None:
            self.btn_heel.clicked.connect(controller.handle_heel_clicked)

        if self.btn_estop is not None:
            self.btn_estop.clicked.connect(controller.handle_estop_clicked)

        if self.pedal_slider is not None:
            self.pedal_slider.valueChanged.connect(controller.handle_pedal_changed)

        if self.knob is not None:
            self.knob.set_callbacks(
                controller.handle_knob_steps,
                controller.handle_knob_push,
            )

    def render(self, state: ViewState):
        if self.lbl_pedal_val is not None:
            self.lbl_pedal_val.setText(state.pedal_percent_text)

        self.status_bar.setText(state.status_text)
        self.info_bar.setText(state.info_text)
        self.action_bar.setText(state.action_text)

        if not state.power_on:
            for led in [
                self.led_ready,
                self.led_run,
                self.led_estop,
                self.led_rpm_calc,
                self.led_param_calc,
                self.led_edit_rpm,
                self.led_edit_d,
                self.led_edit_v,
                self.led_cw,
                self.led_ccw,
            ]:
                led.set_on(False)

            self.display_rpm.set_off()
            self.display_param.set_off()
            self.display_angle.set_off()

            self.banner.setVisible(False)
            self.banner.setText("")

            if self.btn_dir is not None:
                self.btn_dir.setEnabled(False)

            if self.btn_heel is not None:
                self.btn_heel.setEnabled(False)

            if self.btn_estop is not None:
                self.btn_estop.setEnabled(False)
                self.btn_estop.set_latched(False)

            return

        self.banner.setVisible(state.banner_visible)
        self.banner.setText(state.banner_text)
        self._set_banner_style(state.banner_level)

        self.led_ready.set_on(state.ready_led_on)
        self.led_run.set_on(state.run_led_on)
        self.led_estop.set_on(state.estop_led_on)

        self.display_rpm.set_value(state.rpm_text)
        self.led_rpm_calc.set_on(state.rpm_calc_led_on)

        self.display_param.set_title(state.param_title)
        self.display_param.set_value(state.param_text)
        self.led_param_calc.set_on(state.param_calc_led_on)

        self.display_angle.set_value(state.angle_text)
        self.led_cw.set_on(state.cw_led_on)
        self.led_ccw.set_on(state.ccw_led_on)

        self.led_edit_rpm.set_on(state.edit_rpm_led_on)
        self.led_edit_d.set_on(state.edit_d_led_on)
        self.led_edit_v.set_on(state.edit_v_led_on)

        if self.btn_dir is not None:
            self.btn_dir.setEnabled(state.direction_button_enabled)

        if self.btn_heel is not None:
            self.btn_heel.setEnabled(state.heel_button_enabled)
            self.btn_heel.setChecked(state.heel_button_checked)

        if self.btn_estop is not None:
            self.btn_estop.setEnabled(state.estop_button_enabled)
            self.btn_estop.set_latched(state.estop_latched)

        if self.pedal_slider is not None and state.estop_latched and self.pedal_slider.value() != 0:
            self.pedal_slider.blockSignals(True)
            self.pedal_slider.setValue(0)
            self.pedal_slider.blockSignals(False)