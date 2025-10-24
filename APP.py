# -*- coding: utf-8 -*-
"""
Zenith QR — Final version
- Fixed QR size (500px)
- Phoenix logo always 20% with white background
- Robust decoding (pyzbar + OpenCV fallback)
- Light/Dark themes working
"""

import sys, os
from io import BytesIO
from datetime import datetime

import numpy as np
import qrcode
from PIL import Image, ImageDraw
from PIL.ImageQt import ImageQt
from pyzbar.pyzbar import decode as pyzbar_decode

try:
    import cv2
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QTextEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QFileDialog, QMessageBox, QListWidget,
    QSplitter, QFrame, QToolBar, QSlider, QLineEdit, QStatusBar, QCheckBox
)
from PyQt6.QtGui import QPixmap, QImage, QGuiApplication, QIcon, QAction
from PyQt6.QtCore import Qt

# مسیر لوگوی ققنوس
LOGO_PATH = "photo_2025-09-15_19-33-18.PNG"

LIGHT_STYLE = """
QWidget { font-family: "Segoe UI", "IranSans", Arial; font-size: 11pt; background:#ffffff; color:#000; }
QToolBar { background: #f0f0f0; spacing: 10px; padding: 6px; }
QPushButton { border-radius: 10px; padding: 8px 14px; font-weight: 500; }
QPushButton#primary { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #ff8a00, stop:1 #e52e71); color: white; }
QPushButton#secondary { background: #f5f5f5; border: 1px solid #ccc; }
QLabel#logoLabel { margin: 6px; }
QTextEdit { border: 1px solid #ccc; border-radius: 6px; padding: 6px; background:white; color:black; }
QListWidget { border-left: 1px solid #ddd; background:white; }
QStatusBar { background: #fafafa; border-top: 1px solid #ddd; }
"""

DARK_STYLE = """
QWidget { font-family: "Segoe UI", "IranSans", Arial; font-size: 11pt; background:#121212; color:#eee; }
QToolBar { background: #1f1f1f; spacing: 10px; padding: 6px; }
QPushButton { border-radius: 10px; padding: 8px 14px; font-weight: 500; }
QPushButton#primary { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #e52e71, stop:1 #ff8a00); color: white; }
QPushButton#secondary { background: #2a2a2a; border: 1px solid #555; color: #eee; }
QLabel#logoLabel { margin: 6px; }
QTextEdit { border: 1px solid #555; border-radius: 6px; padding: 6px; background:#1e1e1e; color:#eee; }
QListWidget { border-left: 1px solid #444; background:#1a1a1a; color:#ddd; }
QStatusBar { background: #1e1e1e; border-top: 1px solid #444; }
"""

class ZenithQR(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Zenith QR — QR Generator & Reader")
        self.setMinimumSize(900, 650)

        self.current_qr_image = None
        self.logo_image = None
        self.dark_mode = False

        self.init_ui()
        self.apply_styles()
        self.try_load_logo(LOGO_PATH)

    def init_ui(self):
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.addAction(self._make_action("🌗 تغییر تم", self.toggle_theme))
        toolbar.addAction(self._make_action("📂 باز کردن عکس", self.load_image_file))
        toolbar.addAction(self._make_action("ℹ️ درباره", self.show_about))

        self.logo_label = QLabel("لوگو بارگذاری نشده")
        self.logo_label.setObjectName("logoLabel")
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_label.setFixedHeight(120)

        title_lbl = QLabel(
            "<h2>Zenith QR</h2><div style='font-size:10pt'>"
            "پشتیبانی: <a href='https://t.me/farhad182f'>@farhad182f</a></div>"
        )
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setOpenExternalLinks(True)

        self.input_text = QTextEdit()
        self.input_text.setPlaceholderText("🔗 متن یا لینک خود را وارد کنید...")

        gen_btn = QPushButton("🚀 تولید QR")
        gen_btn.setObjectName("primary")
        gen_btn.clicked.connect(self.generate_qr_from_text)

        self.color_fg = QLineEdit("#000000")
        self.color_bg = QLineEdit("#ffffff")
        self.embed_logo_cb = QCheckBox("🔳 قرار دادن لوگو در مرکز QR")
        self.embed_logo_cb.setChecked(True)

        load_btn = QPushButton("📂 باز کردن عکس")
        load_btn.setObjectName("secondary")
        load_btn.clicked.connect(self.load_image_file)

        paste_btn = QPushButton("📋 از کلیپ‌بورد")
        paste_btn.clicked.connect(self.paste_image_from_clipboard)

        save_btn = QPushButton("💾 ذخیره تصویر")
        save_btn.clicked.connect(self.save_current_qr)

        copy_btn = QPushButton("📋 کپی تصویر")
        copy_btn.clicked.connect(self.copy_image_to_clipboard)

        left_v = QVBoxLayout()
        left_v.addWidget(toolbar)
        left_v.addWidget(self.logo_label)
        left_v.addWidget(title_lbl)
        left_v.addWidget(self.input_text, 3)

        row_color = QHBoxLayout()
        row_color.addWidget(QLabel("جلو:"))
        row_color.addWidget(self.color_fg)
        row_color.addWidget(QLabel("پس‌زمینه:"))
        row_color.addWidget(self.color_bg)
        left_v.addLayout(row_color)

        left_v.addWidget(self.embed_logo_cb)
        left_v.addWidget(gen_btn)

        row1 = QHBoxLayout()
        row1.addWidget(load_btn)
        row1.addWidget(paste_btn)
        left_v.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(save_btn)
        row2.addWidget(copy_btn)
        left_v.addLayout(row2)

        left_frame = QFrame()
        left_frame.setLayout(left_v)

        self.preview_label = QLabel()
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setStyleSheet("border:1px solid #888; border-radius:8px;")
        self.preview_label.setScaledContents(False)

        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setRange(30, 200)
        self.zoom_slider.setValue(100)
        self.zoom_slider.valueChanged.connect(self.on_zoom_changed)

        self.decoded_text = QTextEdit()
        self.decoded_text.setReadOnly(True)
        self.decoded_text.setPlaceholderText("📖 متن رمزگشایی شده...")

        right_v = QVBoxLayout()
        right_v.addWidget(self.preview_label, 4)
        right_v.addWidget(QLabel("بزرگنمایی:"))
        right_v.addWidget(self.zoom_slider)
        right_v.addWidget(QLabel("نتیجه رمزگشایی:"))
        right_v.addWidget(self.decoded_text, 2)
        right_frame = QFrame()
        right_frame.setLayout(right_v)

        self.history_list = QListWidget()
        self.history_list.setMaximumWidth(300)
        self.history_list.itemClicked.connect(self.on_history_clicked)

        center = QSplitter(Qt.Orientation.Horizontal)
        center.addWidget(left_frame)
        center.addWidget(right_frame)
        center.addWidget(self.history_list)
        center.setSizes([300, 500, 200])

        main_layout = QVBoxLayout()
        main_layout.addWidget(center)
        self.status = QStatusBar()
        main_layout.addWidget(self.status)
        self.setLayout(main_layout)

    def _make_action(self, text, fn):
        a = QAction(text, self)
        a.triggered.connect(fn)
        return a

    def try_load_logo(self, path):
        if os.path.exists(path):
            img = Image.open(path).convert("RGBA")
            preview = img.copy()
            preview.thumbnail((100, 100))
            qim = ImageQt(preview)
            self.logo_label.setPixmap(QPixmap.fromImage(QImage(qim)))
            self.logo_image = img
            self.setWindowIcon(QIcon(QPixmap.fromImage(QImage(qim))))
        else:
            self.logo_label.setText("❌ لوگو یافت نشد")

    def generate_qr_from_text(self):
        text = self.input_text.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "⚠️", "لطفاً متنی وارد کنید.")
            return
        size = 500
        fg = self.color_fg.text()
        bg = self.color_bg.text()
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H)
        qr.add_data(text)
        qr.make(fit=True)
        img = qr.make_image(fill_color=fg, back_color=bg).convert("RGBA")
        img = img.resize((size, size))
        if self.embed_logo_cb.isChecked() and self.logo_image:
            img = self.embed_logo(img, self.logo_image, size)
        self.current_qr_image = img
        self.set_preview(img)
        self.decoded_text.clear()
        self.decode_current()
        self.history_list.insertItem(0, f"[{datetime.now().strftime('%H:%M:%S')}] Generated: {text}")
        self.status.showMessage("✅ QR ساخته شد", 3000)

    def embed_logo(self, qr_img, logo_img, final_size):
        qr = qr_img.copy()
        logo_size = int(final_size * 0.2)
        logo = logo_img.copy()
        logo.thumbnail((logo_size, logo_size))

        pad = 10
        bg_size = (logo.width+pad, logo.height+pad)
        bg = Image.new("RGBA", bg_size, (255,255,255,230))
        mask = Image.new("L", bg_size, 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0,0,bg_size[0], bg_size[1]), fill=255)
        bg.putalpha(mask)

        lx = (qr.width - logo.width)//2
        ly = (qr.height - logo.height)//2
        qr.paste(bg, (lx-pad//2, ly-pad//2), bg)
        qr.paste(logo, (lx, ly), logo)
        return qr

    def set_preview(self, pil_img):
        qim = ImageQt(pil_img)
        qimage = QImage(qim)
        pix = QPixmap.fromImage(qimage)
        zoom = self.zoom_slider.value() / 100.0
        scaled = pix.scaled(int(pix.width()*zoom), int(pix.height()*zoom),
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)
        self.preview_label.setPixmap(scaled)

    def on_zoom_changed(self):
        if self.current_qr_image:
            self.set_preview(self.current_qr_image)

    def decode_current(self):
        if not self.current_qr_image:
            return
        arr = np.array(self.current_qr_image.convert("RGB"))
        decoded_texts = []

        try:
            results = pyzbar_decode(arr)
            if results:
                decoded_texts = [r.data.decode("utf-8", errors="ignore") for r in results]
        except Exception:
            pass

        if not decoded_texts and HAS_CV2:
            try:
                gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
                detector = cv2.QRCodeDetector()
                data, _, _ = detector.detectAndDecode(gray)
                if data:
                    decoded_texts.append(data)
            except Exception:
                pass

        if decoded_texts:
            self.decoded_text.setPlainText("\n\n".join(decoded_texts))
            self.status.showMessage("📖 رمزگشایی موفق", 3000)
        else:
            self.decoded_text.setPlainText("❌ QR معتبر یافت نشد\n\nپیشنهاد: اندازه لوگو را کوچکتر کنید یا تصویر روشن‌تر بگذارید.")
            self.status.showMessage("⚠️ رمزگشایی ناموفق", 4000)

    def load_image_file(self):
        fname, _ = QFileDialog.getOpenFileName(self, "باز کردن", "", "Images (*.png *.jpg *.jpeg)")
        if fname:
            pil = Image.open(fname).convert("RGBA")
            self.current_qr_image = pil
            self.set_preview(pil)
            self.decode_current()

    def paste_image_from_clipboard(self):
        img = QGuiApplication.clipboard().image()
        if img.isNull():
            return
        buffer = BytesIO()
        img.save(buffer, "PNG")
        pil = Image.open(buffer).convert("RGBA")
        self.current_qr_image = pil
        self.set_preview(pil)
        self.decode_current()

    def save_current_qr(self):
        if not self.current_qr_image:
            return
        fname, _ = QFileDialog.getSaveFileName(self, "ذخیره", "qrcode.png", "PNG (*.png)")
        if fname:
            self.current_qr_image.save(fname)

    def copy_image_to_clipboard(self):
        if not self.current_qr_image:
            return
        qim = ImageQt(self.current_qr_image)
        QGuiApplication.clipboard().setImage(QImage(qim))

    def on_history_clicked(self, item):
        QMessageBox.information(self, "تاریخچه", item.text())

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.apply_styles()

    def apply_styles(self):
        if self.dark_mode:
            self.setStyleSheet(DARK_STYLE)
        else:
            self.setStyleSheet(LIGHT_STYLE)

    def show_about(self):
        QMessageBox.information(self, "About Zenith QR",
                                "🚀 Zenith QR — تولید و خواندن \n\n"
                                "👤 پشتیبانی: @farhad182f")

def main():
    app = QApplication(sys.argv)
    window = ZenithQR()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
