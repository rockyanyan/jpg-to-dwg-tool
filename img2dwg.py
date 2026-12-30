#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图片转 DWG 桌面小工具 (v2)
将 nasji.com/zh/jpg-to-dwg 的在线转换功能封装为 Windows 桌面程序：
  - 拖放 / 选择 / Ctrl+V 粘贴截图，批量队列
  - Otsu 去噪、细线中心线化、实心区域沿边描摹、OCR 文字
  - 输出原生 DWG 2018 或 DXF
  - 原图 / 矢量结果 / 叠加对比预览（滚轮缩放、拖动平移）
  - 调用 nasji.com 公开转换接口（免费、无需账号，需联网）
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import requests
from PySide6.QtCore import QObject, QPointF, QRectF, QSettings, QStandardPaths, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import (
    QColor, QDesktopServices, QFont, QIcon, QImage, QImageReader,
    QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QShortcut,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QFileDialog,
    QFrame, QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMenu,
    QProgressBar, QPushButton, QRadioButton, QSlider, QSizePolicy, QSplitter,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

API_URL = "https://nasji.com/api/convert"
SOURCE_URL = "https://nasji.com/zh/jpg-to-dwg"
MAX_BYTES = 100 * 1024 * 1024
IMAGE_EXTS = {"png", "jpg", "jpeg", "webp", "gif", "bmp", "tiff", "tif", "avif", "svg", "ico"}
ALLOWED_EXTS = IMAGE_EXTS | {"dxf"}
PREVIEW_DIR = Path(tempfile.gettempdir()) / "ImgToDwgTool" / "preview"

STATUS_WAIT = "等待"
STATUS_RUNNING = "转换中"
STATUS_DONE = "已完成"
STATUS_FAILED = "失败"

CLOUD_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
<path d="M18 7.1Q17.4 7 17.2 6.5Q16.1 4.1 13.6 2.9Q11.2 1.7 8.5 2.1Q6.1 2.5 4.3 4.3Q2.6 6.1 2.1 8.6Q1.8 10.1 2.2 11.5Q2.2 12 1.8 12.4Q1 13.2 0.5 14.3Q0 15.3 0 16.5Q0 18 0.8 19.2Q1.5 20.5 2.8 21.2Q4 22 5.5 22H16.5Q18.6 22 20.3 21Q22 20 23 18.3Q24 16.5 24 14.5Q24 11.8 22.3 9.7Q20.6 7.7 18 7.1ZM16.5 20H5.5Q4.1 20 3 18.9Q2 17.9 2 16.5Q2 15.7 2.3 15.1Q2.6 14.4 3.2 13.9Q3.8 13.3 4 12.6Q4.2 11.9 4.1 11.1Q3.9 10.1 4.1 8.9Q4.4 7.1 5.7 5.7Q7 4.4 8.9 4.1Q9.4 4 10 4Q11.8 4 13.2 4.9Q14.6 5.8 15.4 7.4Q15.8 8.1 16.3 8.5Q16.9 8.9 17.6 9.1Q19.5 9.5 20.8 11Q22 12.5 22 14.5Q22 16 21.2 17.2Q20.5 18.5 19.2 19.2Q18 20 16.5 20ZM15.1 12.3Q15.4 12.5 15.4 13Q15.4 13.4 15.1 13.7Q14.8 14 14.4 14Q14 14 13.7 13.7L12 12V16.9Q12 17.4 11.7 17.7Q11.4 18 11 18Q10.6 18 10.3 17.7Q10 17.4 10 16.9V12L8.3 13.7Q8 14 7.6 14Q7.2 14 6.9 13.7Q6.6 13.4 6.6 13Q6.6 12.5 6.9 12.3L9.6 9.6Q10.2 9 11 9H11Q11.8 9 12.4 9.6Z"/>
</svg>"""

STYLE = """
QWidget {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px; color: #0f172a; background: #f6f8fc;
}
QMainWindow, QSplitter { background: #f6f8fc; }
QFrame#card {
    background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px;
}
QFrame#drop {
    background: #f8fbff; border: 2px dashed #cbd5e1; border-radius: 14px;
}
QFrame#drop[hover="true"] {
    background: #eff6ff; border: 2px dashed #2563eb;
}
QLabel#h1 { font-size: 21px; font-weight: 700; color: #0f172a; }
QLabel#h2 { font-size: 14px; font-weight: 600; color: #0f172a; }
QLabel#muted { font-size: 12px; color: #64748b; }
QLabel#tiny { font-size: 11px; color: #94a3b8; }
QLabel#badge {
    font-size: 11px; color: #475569; background: #f1f5f9;
    border: 1px solid #e2e8f0; border-radius: 10px; padding: 2px 9px;
}
QLabel#pill {
    font-size: 11px; font-weight: 600; color: #1d4ed8;
    background: #eff6ff; border: 1px solid #dbeafe;
    border-radius: 12px; padding: 3px 12px;
}
QLabel#link { font-size: 12px; color: #2563eb; }
QPushButton {
    background: #ffffff; color: #334155; border: 1px solid #dbe2ec;
    border-radius: 8px; padding: 6px 13px; min-height: 30px;
}
QPushButton:hover { background: #f8fafc; border-color: #94a3b8; color: #0f172a; }
QPushButton:pressed { background: #eef2f7; }
QPushButton:disabled { color: #94a3b8; background: #f8fafc; border-color: #e2e8f0; }
QPushButton#primary {
    background: #2563eb; color: #ffffff; border: 1px solid #2563eb;
    font-weight: 600; font-size: 14px; padding: 9px 18px; min-height: 38px;
}
QPushButton#primary:hover { background: #1d4ed8; border-color: #1d4ed8; }
QPushButton#primary:disabled { background: #93c5fd; border-color: #93c5fd; color: #eff6ff; }
QPushButton#seg {
    background: transparent; border: none; border-radius: 18px;
    padding: 6px 18px; font-weight: 600; color: #64748b; min-height: 30px;
}
QPushButton#seg:checked {
    background: #2563eb; color: #ffffff;
}
QPushButton#seg:hover:!checked { color: #1d4ed8; background: #eff6ff; }
QPushButton#tool {
    background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 7px;
    padding: 4px 9px; min-height: 26px; min-width: 28px; font-size: 12px;
}
QRadioButton { spacing: 6px; color: #475569; }
QRadioButton::indicator {
    width: 14px; height: 14px; border-radius: 7px;
    border: 2px solid #cbd5e1; background: #ffffff;
}
QRadioButton::indicator:checked { border: 2px solid #2563eb; background: #2563eb; }
QCheckBox { spacing: 6px; color: #64748b; font-size: 12px; }
QCheckBox::indicator {
    width: 14px; height: 14px; border-radius: 4px;
    border: 1px solid #cbd5e1; background: #ffffff;
}
QCheckBox::indicator:checked { border: 1px solid #2563eb; background: #2563eb; }
QTableWidget {
    background: #ffffff; alternate-background-color: #fafcff;
    border: 1px solid #e2e8f0; border-radius: 8px;
    gridline-color: #eef2f7; outline: 0; selection-background-color: #dbeafe;
}
QTableWidget::item { padding: 4px 8px; border: none; color: #1e293b; }
QTableWidget::item:selected { color: #0f172a; }
QHeaderView::section {
    background: #f8fafc; color: #64748b; border: none;
    border-bottom: 1px solid #e2e8f0; padding: 6px 8px; font-weight: 600; font-size: 12px;
}
QProgressBar {
    background: #e2e8f0; border: none; border-radius: 4px;
    height: 6px; text-align: center; color: transparent;
}
QProgressBar::chunk { background: #2563eb; border-radius: 3px; }
QSlider::groove:horizontal { height: 4px; background: #e2e8f0; border-radius: 2px; }
QSlider::handle:horizontal {
    width: 13px; height: 13px; margin: -5px 0; border-radius: 7px;
    background: #2563eb; border: 2px solid #ffffff;
}
QScrollBar:vertical { background: transparent; width: 9px; margin: 0; }
QScrollBar::handle:vertical { background: #cbd5e1; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 9px; margin: 0; }
QScrollBar::handle:horizontal { background: #cbd5e1; border-radius: 4px; min-width: 24px; }
QMenu { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 6px 16px; border-radius: 5px; }
QMenu::item:selected { background: #eff6ff; color: #1d4ed8; }
"""


@dataclass
class Task:
    src: str
    size: int
    is_temp: bool = False
    status: str = STATUS_WAIT
    output: Optional[str] = None
    detail: str = ""
    error: str = ""
    preview_dxf: Optional[str] = None
    meta: dict = None


def human_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.2f} MB"


def decode_meta(raw: str) -> dict:
    if not raw:
        return {}
    try:
        raw += "=" * (-len(raw) % 4)
        return json.loads(base64.urlsafe_b64decode(raw).decode("utf-8"))
    except Exception:
        return {}


def summarize_meta(meta: dict, elapsed: float) -> str:
    if not meta:
        return f"完成 · {elapsed:.1f}s"
    parts = []
    if "strokes" in meta:
        parts.append(f"{meta['strokes']} 条线")
    if "points" in meta:
        parts.append(f"{meta['points']} 点")
    if meta.get("texts"):
        parts.append(f"{meta['texts']} 处文字")
    return (" · ".join(parts) if parts else "完成") + f" · {elapsed:.1f}s"


def resolve_output(src: str, out_dir: str, ext: str) -> str:
    directory = Path(out_dir) if out_dir else Path(src).parent
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        directory = Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation))
        directory.mkdir(parents=True, exist_ok=True)
    stem = Path(src).stem or "drawing"
    candidate = directory / f"{stem}.{ext}"
    if not candidate.exists():
        return str(candidate)
    for i in range(1, 1000):
        candidate = directory / f"{stem}_{i}.{ext}"
        if not candidate.exists():
            return str(candidate)
    return str(directory / f"{stem}_{int(time.time())}.{ext}")


# ---------------------------------------------------------------------------
# DXF 解析（用于矢量结果预览）
# ---------------------------------------------------------------------------
def load_dxf_entities(path: str):
    """返回 (entities, bbox=(xmin,ymin,xmax,ymax))"""
    import ezdxf

    doc = ezdxf.readfile(path)
    entities = []
    xs, ys = [], []

    def add_point(x, y):
        xs.append(x)
        ys.append(y)

    def collect(ent):
        t = ent.dxftype()
        layer = getattr(ent.dxf, "layer", "0")
        if t == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in ent.get_points("xy")]
            if len(pts) >= 2:
                for x, y in pts:
                    add_point(x, y)
                entities.append(("poly", pts, bool(ent.closed), layer))
        elif t == "POLYLINE":
            pts = [(v.dxf.location.x, v.dxf.location.y) for v in ent.vertices if v.dxftype() == "VERTEX"]
            if len(pts) >= 2:
                for x, y in pts:
                    add_point(x, y)
                entities.append(("poly", pts, bool(ent.is_closed), layer))
        elif t == "LINE":
            a = (ent.dxf.start.x, ent.dxf.start.y)
            b = (ent.dxf.end.x, ent.dxf.end.y)
            add_point(*a)
            add_point(*b)
            entities.append(("line", a, b, layer))
        elif t == "CIRCLE":
            c = (ent.dxf.center.x, ent.dxf.center.y)
            r = float(ent.dxf.radius)
            add_point(c[0] - r, c[1] - r)
            add_point(c[0] + r, c[1] + r)
            entities.append(("circle", c, r, layer))
        elif t == "ARC":
            c = (ent.dxf.center.x, ent.dxf.center.y)
            r = float(ent.dxf.radius)
            a0 = float(ent.dxf.start_angle)
            a1 = float(ent.dxf.end_angle)
            add_point(c[0] - r, c[1] - r)
            add_point(c[0] + r, c[1] + r)
            entities.append(("arc", c, r, a0, a1, layer))
        elif t in ("TEXT", "MTEXT"):
            ins = ent.dxf.insert
            txt = ent.dxf.text if t == "TEXT" else ent.text
            txt = (txt or "").replace("\\P", " ")[:80]
            add_point(ins.x, ins.y)
            entities.append(("text", (ins.x, ins.y), txt, layer))
        elif t in ("SOLID", "3DFACE"):
            pts = [(getattr(ent.dxf, k).x, getattr(ent.dxf, k).y) for k in ("vtx0", "vtx1", "vtx2")]
            for x, y in pts:
                add_point(x, y)
            entities.append(("poly", pts, True, layer))
        elif t == "INSERT":
            try:
                for sub in ent.virtual_entities():
                    collect(sub)
            except Exception:
                pass

    for ent in doc.modelspace():
        try:
            collect(ent)
        except Exception:
            continue
    if not xs:
        return [], (0.0, 0.0, 1.0, 1.0)
    return entities, (min(xs), min(ys), max(xs), max(ys))


# ---------------------------------------------------------------------------
# 转换工作线程（常驻，避免 QThread 生命周期问题）
# ---------------------------------------------------------------------------
class Dispatcher(QObject):
    jobs_ready = Signal(list)


class Converter(QObject):
    started = Signal(int)
    succeeded = Signal(int, str, dict, float)
    preview_ready = Signal(int, str)
    failed = Signal(int, str)
    progressed = Signal(int, int)
    log = Signal(str)
    all_finished = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cancel = False
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "ImgToDwgDesktop/2.0"})

    def cancel(self):
        self._cancel = True

    def _post(self, src: Path, target: str):
        with open(src, "rb") as fh:
            return self.session.post(
                API_URL, files={"file": (src.name, fh)}, data={"target": target},
                timeout=(20, 300),
            )

    def _check_response(self, resp, target: str) -> bytes:
        if resp.status_code != 200:
            msg = ""
            try:
                msg = resp.json().get("error", "")
            except Exception:
                msg = resp.text[:200]
            codes = {
                400: "请求无效或文件为空",
                413: "文件超过 100 MB 上限",
                422: "图像无法识别或描摹，请检查图片内容（建议 300 DPI、JPEG 质量 90 以上）",
            }
            raise RuntimeError(msg or codes.get(resp.status_code, f"服务器返回 {resp.status_code}"))
        content = resp.content
        if len(content) < 32:
            raise RuntimeError("服务器返回的文件不完整")
        if target == "dwg" and not content.startswith((b"AC10", b"AC09", b"AC08", b"AC07", b"AC06", b"AC05", b"AC04", b"AC02", b"AC12")):
            raise RuntimeError("返回的不是有效 DWG 文件")
        return content

    def convert_one(self, src: str, target: str, out_dir: str):
        """返回 (输出路径, 元数据, 预览用 DXF 路径)。预览 DXF 失败不影响转换结果。"""
        file_path = Path(src)
        if not file_path.is_file():
            raise RuntimeError("源文件不存在或已被移动")
        size = file_path.stat().st_size
        if size == 0:
            raise RuntimeError("文件为空")
        if size > MAX_BYTES:
            raise RuntimeError("文件超过 100 MB 上限")
        if file_path.suffix.lower().lstrip(".") not in ALLOWED_EXTS:
            raise RuntimeError(f"不支持的格式：{file_path.suffix}")

        out_path = resolve_output(src, out_dir, target)
        tmp_path = out_path + ".part"
        try:
            try:
                resp = self._post(file_path, target)
                content = self._check_response(resp, target)
            except requests.exceptions.Timeout:
                raise RuntimeError("连接超时，请检查网络后重试")
            except requests.exceptions.ConnectionError:
                raise RuntimeError("无法连接转换服务，请检查网络连接")
            except requests.exceptions.RequestException as exc:
                raise RuntimeError(f"网络错误：{exc}")

            with open(tmp_path, "wb") as out:
                out.write(content)
            os.replace(tmp_path, out_path)
            meta = decode_meta(resp.headers.get("X-Convert-Meta", ""))

            preview_dxf = None
            if target == "dxf":
                preview_dxf = out_path
            elif not self._cancel:
                # 额外取一份 DXF 仅用于矢量预览，不影响交付的 DWG
                try:
                    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
                    digest = hashlib.md5(f"{src}|{size}|{out_path}".encode("utf-8")).hexdigest()[:12]
                    pv = PREVIEW_DIR / f"{Path(src).stem}_{digest}.dxf"
                    if not pv.exists():
                        r2 = self._post(file_path, "dxf")
                        pv.write_bytes(self._check_response(r2, "dxf"))
                    preview_dxf = str(pv)
                except Exception:
                    preview_dxf = None
            return out_path, meta, preview_dxf
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    @Slot(list)
    def run_jobs(self, jobs: list):
        self._cancel = False
        total = len(jobs)
        for done_count, (row, src, target, out_dir) in enumerate(jobs, start=1):
            if self._cancel:
                break
            self.started.emit(row)
            self.log.emit(f"正在转换：{Path(src).name}")
            t0 = time.monotonic()
            try:
                out_path, meta, preview_dxf = self.convert_one(src, target, out_dir)
                self.succeeded.emit(row, out_path, meta, time.monotonic() - t0)
                self.log.emit(f"完成：{Path(out_path).name}（{human_size(os.path.getsize(out_path))}）")
                if preview_dxf:
                    self.preview_ready.emit(row, preview_dxf)
            except Exception as exc:
                self.failed.emit(row, str(exc))
                self.log.emit(f"失败：{Path(src).name} — {exc}")
            self.progressed.emit(done_count, total)
        self.all_finished.emit(self._cancel)


# ---------------------------------------------------------------------------
# 预览画布
# ---------------------------------------------------------------------------
class PreviewCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(320)
        self.setMouseTracking(True)
        self.orig: Optional[QPixmap] = None
        self.ink_bbox = (0.0, 0.0, 1.0, 1.0)
        self.entities = []
        self.dxf_bbox = (0.0, 0.0, 1.0, 1.0)
        self.mode = "overlay"     # orig | vector | overlay
        self.dark = False
        self.opacity = 0.55
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self._drag_pos = None
        self._base_scale = 1.0
        self._origin = QPointF(0, 0)
        self._content = QRectF(0, 0, 1, 1)
        self.setCursor(Qt.OpenHandCursor)

    def clear(self):
        self.orig = None
        self.entities = []
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.update()

    def set_original(self, path: str):
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        img = reader.read()
        self.orig = QPixmap.fromImage(img) if not img.isNull() else None
        if not img.isNull():
            self.ink_bbox = self._detect_ink_bbox(img)
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.update()

    @staticmethod
    def _detect_ink_bbox(img: QImage):
        """检测原图中墨迹外接框，用于叠加对比时与矢量化几何精确对齐。"""
        small = img.scaled(360, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        small = small.convertToFormat(QImage.Format_Grayscale8)
        w, h = small.width(), small.height()
        if w < 2 or h < 2:
            return (0.0, 0.0, float(img.width()), float(img.height()))
        vals = [small.pixel(x, y) & 0xFF for y in range(h) for x in range(w)]
        lo, hi = min(vals), max(vals)
        if hi - lo < 20:
            return (0.0, 0.0, float(img.width()), float(img.height()))
        thr = lo + (hi - lo) * 0.62
        xs, ys = [], []
        for y in range(h):
            for x in range(w):
                if (small.pixel(x, y) & 0xFF) < thr:
                    xs.append(x)
                    ys.append(y)
        if len(xs) < 8:
            return (0.0, 0.0, float(img.width()), float(img.height()))
        xs.sort()
        ys.sort()
        def quantile(arr, q):
            return arr[min(len(arr) - 1, max(0, int(len(arr) * q)))]
        sx, sy = img.width() / w, img.height() / h
        return (quantile(xs, 0.002) * sx, quantile(ys, 0.002) * sy,
                quantile(xs, 0.998) * sx, quantile(ys, 0.998) * sy)

    def set_vector(self, dxf_path: str):
        try:
            self.entities, self.dxf_bbox = load_dxf_entities(dxf_path)
        except Exception:
            self.entities = []
        self.update()

    def has_content(self) -> bool:
        return self.orig is not None or bool(self.entities)

    def _scene_rect(self) -> QRectF:
        """统一的内容坐标系：原图以 (0,0)-(w,h)，矢量映射到相同范围。"""
        if self.orig is not None:
            w, h = float(self.orig.width()), float(self.orig.height())
            if self.entities and self.mode in ("vector", "overlay"):
                x0, y0, x1, y1 = self.dxf_bbox
                ix0, iy0, ix1, iy1 = self.ink_bbox
                # 场景坐标 y 向上，图像 y 向下：墨迹框翻转为 (ix0, h-iy1, ix1, h-iy0)
                tx0, ty0, tx1, ty1 = ix0, h - iy1, ix1, h - iy0
                dx, dy = max(1e-6, x1 - x0), max(1e-6, y1 - y0)
                s = min((tx1 - tx0) / dx, (ty1 - ty0) / dy)
                ox = (tx0 + tx1) / 2 - (x0 + x1) / 2 * s
                oy = (ty0 + ty1) / 2 - (y0 + y1) / 2 * s
                self._vec_map = (s, ox, oy)
            else:
                self._vec_map = (1.0, 0.0, 0.0)
            return QRectF(0, 0, w, h)
        if self.entities:
            x0, y0, x1, y1 = self.dxf_bbox
            self._vec_map = (1.0, 0.0, 0.0)
            return QRectF(x0, y0, max(1e-6, x1 - x0), max(1e-6, y1 - y0))
        return QRectF(0, 0, 1, 1)

    def _to_screen(self, x: float, y: float):
        """场景坐标（与原图一致）→ 屏幕坐标"""
        sx = self._origin.x() + x * self._base_scale * self.zoom + self.pan.x()
        sy = self._origin.y() + (self._content.height() - y) * self._base_scale * self.zoom + self.pan.y()
        return QPointF(sx, sy)

    def _to_vec(self, x: float, y: float):
        """DXF 实体坐标 → 场景坐标 → 屏幕坐标"""
        s, ox, oy = getattr(self, "_vec_map", (1.0, 0.0, 0.0))
        return self._to_screen(x * s + ox, y * s + oy)

    def fit(self):
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self.update()

    def wheelEvent(self, event):
        if not self.has_content():
            return
        factor = 1.18 if event.angleDelta().y() > 0 else 1 / 1.18
        old = self.zoom
        self.zoom = max(0.15, min(12.0, self.zoom * factor))
        # 以鼠标位置为锚点缩放
        anchor = event.position()
        ratio = self.zoom / old
        self.pan = QPointF(
            anchor.x() - (anchor.x() - self.pan.x()) * ratio,
            anchor.y() - (anchor.y() - self.pan.y()) * ratio,
        )
        self.update()
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.has_content():
            self._drag_pos = event.position()
            self.setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None:
            delta = event.position() - self._drag_pos
            self.pan += delta
            self._drag_pos = event.position()
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        self.setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.fit()
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        bg = QColor("#0f172a") if self.dark else QColor("#fbfdff")
        p.fillRect(self.rect(), bg)

        if not self.has_content():
            p.setPen(QColor("#94a3b8"))
            f = QFont("Microsoft YaHei UI", 12)
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignCenter, "选择或拖入图片后，这里将显示原图与矢量化结果对比")
            p.end()
            return

        rect = self._scene_rect()
        self._content = rect
        margin = 28
        avail_w = max(10, self.width() - margin * 2)
        avail_h = max(10, self.height() - margin * 2)
        self._base_scale = min(avail_w / rect.width(), avail_h / rect.height())
        self._origin = QPointF(
            (self.width() - rect.width() * self._base_scale * self.zoom) / 2,
            (self.height() - rect.height() * self._base_scale * self.zoom) / 2,
        )

        # 背景网格
        grid = QColor("#1e293b") if self.dark else QColor("#e9eff7")
        step = 24 * self._base_scale * self.zoom
        while step < 14:
            step *= 2
        if step > 8:
            p.setPen(QPen(grid, 1))
            gx = self._origin.x() % step
            while gx < self.width():
                p.drawLine(QPointF(gx, 0), QPointF(gx, self.height()))
                gx += step
            gy = self._origin.y() % step
            while gy < self.height():
                p.drawLine(QPointF(0, gy), QPointF(self.width(), gy))
                gy += step

        # 原图
        if self.orig is not None and self.mode in ("orig", "overlay"):
            tl = self._to_screen(0, rect.height())
            br = self._to_screen(rect.width(), 0)
            target = QRectF(tl, br)
            if self.mode == "overlay":
                p.setOpacity(self.opacity)
            p.drawPixmap(target, self.orig, QRectF(self.orig.rect()))
            p.setOpacity(1.0)
            p.setPen(QPen(QColor("#cbd5e1"), 1))
            p.drawRect(target)

        # 矢量实体
        if self.entities and self.mode in ("vector", "overlay"):
            self._draw_entities(p)

        p.end()

    def _draw_entities(self, p: QPainter):
        line_col = QColor("#7dd3fc") if self.dark else QColor("#1d4ed8")
        text_col = QColor("#fbbf24") if self.dark else QColor("#b45309")
        fill_col = QColor(56, 189, 248, 45) if self.dark else QColor(37, 99, 235, 28)
        pen = QPen(line_col, 1.6)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        f = QFont("Consolas", 9)
        p.setFont(f)

        for ent in self.entities:
            kind = ent[0]
            layer = ent[-1]
            if layer and "TEXT" in layer:
                p.setPen(QPen(text_col, 1.4))
            else:
                p.setPen(pen)
            try:
                if kind == "poly":
                    _, pts, closed, _ = ent
                    path = QPainterPath()
                    first = self._to_vec(*pts[0])
                    path.moveTo(first)
                    for x, y in pts[1:]:
                        path.lineTo(self._to_vec(x, y))
                    if closed:
                        path.closeSubpath()
                        p.setBrush(fill_col)
                    else:
                        p.setBrush(Qt.NoBrush)
                    p.drawPath(path)
                    p.setBrush(Qt.NoBrush)
                elif kind == "line":
                    _, a, b, _ = ent
                    p.drawLine(self._to_vec(*a), self._to_vec(*b))
                elif kind == "circle":
                    _, c, r, _ = ent
                    pt = self._to_vec(*c)
                    pr = self._to_vec(c[0] + r, c[1])
                    p.drawEllipse(pt, abs(pr.x() - pt.x()), abs(pr.x() - pt.x()))
                elif kind == "arc":
                    _, c, r, a0, a1, _ = ent
                    tl = self._to_vec(c[0] - r, c[1] + r)
                    br = self._to_vec(c[0] + r, c[1] - r)
                    rect = QRectF(tl, br)
                    span = (a1 - a0) % 360
                    if span == 0:
                        span = 360
                    p.drawArc(rect, int(-a1 * 16), int(-span * 16))
                elif kind == "text":
                    _, pos, txt, _ = ent
                    pt = self._to_vec(*pos)
                    p.drawText(pt, txt)
            except Exception:
                continue


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("ImgToDwgTool", "NasjiConverter")
        self.tasks: list[Task] = []
        self.current_row = -1
        self._busy_tick = 0
        self._base_status = "就绪 — 拖入图片或粘贴截图即可开始"

        self.setWindowTitle("JPG → DWG 转换器")
        icon_path = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "app_icon.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setAcceptDrops(True)
        self.resize(1180, 760)
        self.setMinimumSize(920, 620)
        self.setStyleSheet(STYLE)

        self._build_ui()
        self._load_settings()
        self._start_worker()
        self._install_shortcuts()

        if len(sys.argv) > 1 and sys.argv[1] != "--cli":
            self.add_files([a for a in sys.argv[1:] if os.path.isfile(a)])

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(20, 14, 20, 12)
        lay.setSpacing(12)

        # ---- Header ----
        head = QHBoxLayout()
        icon_lbl = QLabel()
        ic = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "app_icon.ico"
        if ic.exists():
            icon_lbl.setPixmap(QIcon(str(ic)).pixmap(34, 34))
        title = QLabel("JPG → DWG 转换器")
        title.setObjectName("h1")
        pill = QLabel("永久免费 · 无需注册 · 无水印")
        pill.setObjectName("pill")
        head.addWidget(icon_lbl)
        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(pill)
        head.addStretch(1)
        link = QLabel(f'<a href="{SOURCE_URL}" style="text-decoration:none;color:#2563eb;">功能来源：nasji.com</a>')
        link.setObjectName("link")
        link.setOpenExternalLinks(True)
        head.addWidget(link)
        lay.addLayout(head)

        # ---- Main split ----
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(14)
        left = QWidget()
        llay = QVBoxLayout(left)
        llay.setContentsMargins(0, 0, 0, 0)
        llay.setSpacing(12)

        # 1) Format & output settings card
        cfg = QFrame()
        cfg.setObjectName("card")
        cl = QVBoxLayout(cfg)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(10)

        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel("输出格式"))
        fmt_row.addStretch(1)
        self.btn_dwg = QPushButton("DWG")
        self.btn_dxf = QPushButton("DXF")
        for b in (self.btn_dwg, self.btn_dxf):
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setAutoExclusive(True)
            fmt_row.addWidget(b)
        self.btn_dwg.setChecked(True)
        fmt_row.addSpacing(4)
        fmt_lbl = QLabel("输出")
        fmt_lbl.setObjectName("muted")
        fmt_row.addWidget(fmt_lbl)
        cl.addLayout(fmt_row)

        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("保存到"))
        self.rb_same = QRadioButton("源文件目录")
        self.rb_custom = QRadioButton("指定目录")
        self.rb_same.setChecked(True)
        out_row.addWidget(self.rb_same)
        out_row.addWidget(self.rb_custom)
        self.out_edit = QLabel("未指定")
        self.out_edit.setObjectName("tiny")
        self.out_edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        out_row.addWidget(self.out_edit, 1)
        browse = QPushButton("浏览…")
        browse.setObjectName("tool")
        browse.clicked.connect(self.pick_output_dir)
        out_row.addWidget(browse)
        cl.addLayout(out_row)
        self.btn_dwg.toggled.connect(lambda: self.settings.setValue("target", "dwg" if self.btn_dwg.isChecked() else "dxf"))
        llay.addWidget(cfg)

        # 2) Dropzone
        self.drop = DropZone()
        self.drop.clicked.connect(self.pick_files)
        llay.addWidget(self.drop)

        # 3) Queue card
        qcard = QFrame()
        qcard.setObjectName("card")
        ql = QVBoxLayout(qcard)
        ql.setContentsMargins(12, 10, 12, 12)
        ql.setSpacing(8)
        qh = QHBoxLayout()
        qtitle = QLabel("转换队列")
        qtitle.setObjectName("h2")
        self.lbl_count = QLabel("0 个文件")
        self.lbl_count.setObjectName("tiny")
        qh.addWidget(qtitle)
        qh.addWidget(self.lbl_count)
        qh.addStretch(1)
        b1 = QPushButton("清除已完成")
        b1.setObjectName("tool")
        b1.clicked.connect(self.clear_done)
        b2 = QPushButton("清空")
        b2.setObjectName("tool")
        b2.clicked.connect(self.clear_all)
        qh.addWidget(b1)
        qh.addWidget(b2)
        ql.addLayout(qh)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["文件", "状态", "转换结果"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setColumnWidth(1, 66)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.Fixed)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.currentCellChanged.connect(self.on_selection_changed)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)
        self.table.doubleClicked.connect(self.open_selected_output)
        ql.addWidget(self.table, 1)
        llay.addWidget(qcard, 1)

        # 4) Action card
        act = QFrame()
        act.setObjectName("card")
        al = QVBoxLayout(act)
        al.setContentsMargins(12, 10, 12, 10)
        al.setSpacing(8)
        self.btn_run = QPushButton("开始转换")
        self.btn_run.setObjectName("primary")
        self.btn_run.clicked.connect(self.start_conversion)
        al.addWidget(self.btn_run)
        foot_row = QHBoxLayout()
        self.cb_open_dir = QCheckBox("完成后打开输出文件夹")
        foot_row.addWidget(self.cb_open_dir)
        foot_row.addStretch(1)
        btn_open = QPushButton("打开输出目录")
        btn_open.setObjectName("tool")
        btn_open.clicked.connect(self.open_last_dir)
        foot_row.addWidget(btn_open)
        al.addLayout(foot_row)
        llay.addWidget(act)

        split.addWidget(left)

        # ---- Right: preview ----
        pc = QFrame()
        pc.setObjectName("card")
        pl = QVBoxLayout(pc)
        pl.setContentsMargins(14, 12, 14, 12)
        pl.setSpacing(10)

        self.canvas = PreviewCanvas()
        pt = QHBoxLayout()
        h = QLabel("预览")
        h.setObjectName("h2")
        pt.addWidget(h)
        pt.addSpacing(14)
        self.btn_orig = QPushButton("原图")
        self.btn_vec = QPushButton("矢量结果")
        self.btn_overlay = QPushButton("叠加对比")
        for b in (self.btn_orig, self.btn_vec, self.btn_overlay):
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setAutoExclusive(True)
            pt.addWidget(b)
        self.btn_overlay.setChecked(True)
        pt.addStretch(1)
        self.btn_theme = QPushButton("深色底")
        self.btn_theme.setObjectName("tool")
        self.btn_theme.clicked.connect(self.toggle_theme)
        for txt, fn in [("−", self.zoom_out), ("适应", self.canvas.fit), ("+", self.zoom_in)]:
            b = QPushButton(txt)
            b.setObjectName("tool")
            b.clicked.connect(fn)
            pt.addWidget(b)
        pt.addWidget(self.btn_theme)
        self.btn_orig.toggled.connect(lambda: self.set_mode("orig"))
        self.btn_vec.toggled.connect(lambda: self.set_mode("vector"))
        self.btn_overlay.toggled.connect(lambda: self.set_mode("overlay"))
        pl.addLayout(pt)

        pl.addWidget(self.canvas, 1)

        op_row = QHBoxLayout()
        op_row.addWidget(QLabel("原图透明度"))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(55)
        self.slider.setFixedWidth(180)
        self.slider.valueChanged.connect(self.on_opacity)
        op_row.addWidget(self.slider)
        op_row.addStretch(1)
        self.lbl_zoom = QLabel("滚轮缩放 · 拖动平移 · 双击适应")
        self.lbl_zoom.setObjectName("tiny")
        op_row.addWidget(self.lbl_zoom)
        pl.addLayout(op_row)

        info = QFrame()
        info.setObjectName("card")
        il = QHBoxLayout(info)
        il.setContentsMargins(12, 8, 12, 8)
        self.info_lbl = QLabel("未选择文件")
        self.info_lbl.setObjectName("muted")
        il.addWidget(self.info_lbl, 1)
        self.btn_open_out = QPushButton("打开结果")
        self.btn_open_out.setObjectName("tool")
        self.btn_open_out.setEnabled(False)
        self.btn_open_out.clicked.connect(self.open_selected_output)
        il.addWidget(self.btn_open_out)
        pl.addWidget(info)

        split.addWidget(pc)
        split.setSizes([420, 740])
        lay.addWidget(split, 1)

        # ---- Status bar ----
        sb = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setFixedWidth(160)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.status_lbl = QLabel(self._base_status)
        self.status_lbl.setObjectName("muted")
        sb.addWidget(self.progress)
        sb.addSpacing(8)
        sb.addWidget(self.status_lbl, 1)
        lay.addLayout(sb)

    def _load_settings(self):
        fmt = self.settings.value("target", "dwg")
        (self.btn_dwg if fmt == "dwg" else self.btn_dxf).setChecked(True)
        custom = self.settings.value("custom_dir", "")
        self.custom_dir = custom
        if custom:
            self.rb_custom.setChecked(True)
            self.out_edit.setText(custom)
        self.cb_open_dir.setChecked(bool(self.settings.value("open_dir", False)))
        self.cb_open_dir.toggled.connect(lambda v: self.settings.setValue("open_dir", v))

    def _start_worker(self):
        """单条常驻工作线程：全程不 deleteLater，杜绝悬空指针。"""
        self.worker = Converter()
        self.dispatcher = Dispatcher()
        self.worker_thread = QThread(self)
        self.worker.moveToThread(self.worker_thread)
        self.dispatcher.jobs_ready.connect(self.worker.run_jobs)
        self.worker.started.connect(self.on_started)
        self.worker.succeeded.connect(self.on_succeeded)
        self.worker.preview_ready.connect(self.on_preview_ready)
        self.worker.failed.connect(self.on_failed)
        self.worker.progressed.connect(self.on_progress)
        self.worker.log.connect(lambda s: self._set_status(s))
        self.worker.all_finished.connect(self.on_all_finished)
        self.worker_thread.start()
        self.busy_timer = QTimer(self)
        self.busy_timer.timeout.connect(self._busy_animation)
        self.busy_timer.start(700)

    def _install_shortcuts(self):
        QShortcut(QKeySequence.Paste, self, activated=self.paste_from_clipboard)
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.pick_files)
        QShortcut(QKeySequence("Delete"), self, activated=self.remove_selected)

    def _is_running(self) -> bool:
        return getattr(self, "_running", False)

    def _set_status(self, text: str, pct: Optional[int] = None):
        self._base_status = text
        self.status_lbl.setText(text)
        if pct is not None and not self._is_running():
            self.progress.setRange(0, 100)
            self.progress.setValue(pct)

    def _busy_animation(self):
        if self._is_running():
            self._busy_tick = (self._busy_tick + 1) % 4
            self.status_lbl.setText(self._base_status + " " + ("·" * self._busy_tick))

    # ---------------- Input ----------------
    def pick_files(self):
        flt = "图片与 DXF (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.tif *.tiff *.avif *.svg *.ico *.dxf);;所有文件 (*.*)"
        paths, _ = QFileDialog.getOpenFileNames(self, "选择要转换的图片", self.settings.value("last_dir", ""), flt)
        if paths:
            self.settings.setValue("last_dir", str(Path(paths[0]).parent))
            self.add_files(paths)

    def pick_output_dir(self):
        d = QFileDialog.getExistingDirectory(self, "选择输出文件夹", self.custom_dir or "")
        if d:
            self.custom_dir = d
            self.settings.setValue("custom_dir", d)
            self.rb_custom.setChecked(True)
            self.out_edit.setText(d)

    def paste_from_clipboard(self):
        cb = QApplication.clipboard()
        md = cb.mimeData()
        if md.hasUrls():
            urls = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
            if urls:
                self.add_files(urls)
                return
        img = cb.image()
        if img.isNull():
            self._set_status("剪贴板中没有图片或文件路径")
            return
        tmp_dir = Path(tempfile.gettempdir()) / "ImgToDwgTool"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        path = tmp_dir / f"剪贴板截图_{time.strftime('%Y%m%d_%H%M%S')}.png"
        if img.save(str(path), "PNG"):
            self.add_files([str(path)], temp=True)
        else:
            self._set_status("保存剪贴板截图失败")

    def add_files(self, paths: list[str], temp: bool = False):
        added, skipped = 0, []
        for p in paths:
            p = os.path.abspath(p)
            ext = Path(p).suffix.lower().lstrip(".")
            if ext not in ALLOWED_EXTS:
                skipped.append(Path(p).name)
                continue
            size = os.path.getsize(p)
            if size > MAX_BYTES:
                skipped.append(f"{Path(p).name}（超过 100 MB）")
                continue
            t = Task(src=p, size=size, is_temp=temp)
            self.tasks.append(t)
            self._append_row(t)
            added += 1
        self.lbl_count.setText(f"{len(self.tasks)} 个文件")
        if skipped:
            self._set_status("已跳过：" + "、".join(skipped[:4]) + ("…" if len(skipped) > 4 else ""))
        elif added:
            self._set_status(f"已添加 {added} 个文件，点击「开始转换」")
            self.table.selectRow(len(self.tasks) - added)
        self._update_run_button()

    def _append_row(self, t: Task, row: Optional[int] = None):
        if row is None:
            row = self.table.rowCount()
            self.table.insertRow(row)
        items = [QTableWidgetItem(Path(t.src).name), QTableWidgetItem(t.status), QTableWidgetItem(t.detail)]
        for col, it in enumerate(items):
            it.setTextAlignment(Qt.AlignVCenter | (Qt.AlignLeft if col != 1 else Qt.AlignHCenter))
            self.table.setItem(row, col, it)
        self._color_row(row, t.status)
        return row

    def _color_row(self, row: int, status: str):
        colors = {
            STATUS_WAIT: ("#64748b", "#f8fafc"),
            STATUS_RUNNING: ("#1d4ed8", "#eff6ff"),
            STATUS_DONE: ("#15803d", "#dcfce7"),
            STATUS_FAILED: ("#b91c1c", "#fee2e2"),
        }
        fg, bg = colors.get(status, ("#0f172a", "#ffffff"))
        it = self.table.item(row, 1)
        if it:
            it.setText(status)
            it.setForeground(QColor(fg))
            it.setBackground(QColor(bg))
            f = QFont()
            f.setBold(status in (STATUS_RUNNING, STATUS_DONE, STATUS_FAILED))
            it.setFont(f)

    def _effective_out_dir(self, t: Task) -> str:
        if self.rb_custom.isChecked() and self.custom_dir:
            return self.custom_dir
        if t.is_temp:
            return QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
        return str(Path(t.src).parent)

    def _target(self) -> str:
        return "dwg" if self.btn_dwg.isChecked() else "dxf"

    def _update_run_button(self):
        running = self._is_running()
        pending = any(t.status == STATUS_WAIT for t in self.tasks)
        self.btn_run.setEnabled(not running and pending)
        self.btn_run.setText("停止转换" if running else "开始转换")
        if running:
            self.progress.setRange(0, 0)

    # ---------------- Conversion ----------------
    def start_conversion(self):
        if self._is_running():
            self.worker.cancel()
            self.progress.setRange(0, 100)
            self._set_status("正在停止…")
            return
        jobs = []
        for row, t in enumerate(self.tasks):
            if t.status in (STATUS_WAIT, STATUS_FAILED):
                t.status, t.error, t.detail = STATUS_WAIT, "", ""
                self._color_row(row, STATUS_WAIT)
                self.table.item(row, 2).setText("")
                jobs.append((row, t.src, self._target(), self._effective_out_dir(t)))
        if not jobs:
            self._set_status("没有待转换的文件")
            return
        self._running = True
        self.table.selectRow(jobs[0][0])
        self.progress.setRange(0, 0)
        self._set_status(f"正在转换 {len(jobs)} 个文件（上传并描摹，约需数秒）…")
        self._update_run_button()
        self.dispatcher.jobs_ready.emit(jobs)

    def on_started(self, row: int):
        self.tasks[row].status = STATUS_RUNNING
        self._color_row(row, STATUS_RUNNING)
        self.table.item(row, 2).setText("上传并描摹线条…")

    def on_succeeded(self, row: int, out_path: str, meta: dict, elapsed: float):
        t = self.tasks[row]
        t.status, t.output, t.meta = STATUS_DONE, out_path, meta
        t.detail = summarize_meta(meta, elapsed)
        self._color_row(row, STATUS_DONE)
        self.table.item(row, 2).setText(t.detail)
        self.table.item(row, 2).setToolTip("\n".join(str(n) for n in (meta.get("notes") or [])))
        if row == self.current_row:
            self._refresh_info()

    def on_preview_ready(self, row: int, dxf_path: str):
        self.tasks[row].preview_dxf = dxf_path
        if row == self.current_row:
            self.canvas.set_vector(dxf_path)
            if self.canvas.orig is not None:
                self.btn_overlay.setChecked(True)
                self.set_mode("overlay")
            else:
                self.btn_vec.setChecked(True)
                self.set_mode("vector")
            self._refresh_info()

    def on_failed(self, row: int, msg: str):
        t = self.tasks[row]
        t.status, t.error = STATUS_FAILED, msg
        self._color_row(row, STATUS_FAILED)
        self.table.item(row, 2).setText(msg)
        self.table.item(row, 2).setToolTip(msg)
        if row == self.current_row:
            self._refresh_info()

    def on_progress(self, done: int, total: int):
        self._set_status(f"进度 {done} / {total}", done)

    def on_all_finished(self, cancelled: bool):
        self._running = False
        self.progress.setRange(0, 100)
        done = sum(1 for t in self.tasks if t.status == STATUS_DONE)
        failed = sum(1 for t in self.tasks if t.status == STATUS_FAILED)
        msg = f"全部完成：{done} 个成功" + (f"，{failed} 个失败" if failed else "")
        if cancelled:
            msg = "已停止 · " + msg
        self._set_status(msg, done)
        self._update_run_button()
        if self.cb_open_dir.isChecked():
            outs = [t.output for t in self.tasks if t.status == STATUS_DONE and t.output]
            if outs:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(outs[-1]).parent)))

    # ---------------- Preview ----------------
    def on_selection_changed(self, row: int, *_):
        if row < 0 or row >= len(self.tasks):
            return
        self.current_row = row
        t = self.tasks[row]
        self.canvas.clear()
        self.btn_open_out.setEnabled(bool(t.output and os.path.isfile(t.output)))
        if Path(t.src).suffix.lower().lstrip(".") in IMAGE_EXTS:
            self.canvas.set_original(t.src)
        if t.preview_dxf and os.path.isfile(t.preview_dxf):
            self.canvas.set_vector(t.preview_dxf)
        if t.preview_dxf and self.canvas.orig is not None:
            self.btn_overlay.setChecked(True)
            self.set_mode("overlay")
        elif t.preview_dxf:
            self.btn_vec.setChecked(True)
            self.set_mode("vector")
        else:
            self.btn_orig.setChecked(True)
            self.set_mode("orig")
        self._refresh_info()

    def _refresh_info(self):
        if self.current_row < 0 or self.current_row >= len(self.tasks):
            return
        t = self.tasks[self.current_row]
        parts = [Path(t.src).name, human_size(t.size)]
        if t.meta:
            if t.meta.get("srcW") and t.meta.get("srcH"):
                parts.append(f"{t.meta['srcW']}×{t.meta['srcH']}")
            if t.meta.get("threshold"):
                parts.append(f"阈值 {t.meta['threshold']}")
        if t.detail:
            parts.append(t.detail)
        if t.output:
            parts.append("→ " + Path(t.output).name)
        self.info_lbl.setText("   |   ".join(parts))
        self.info_lbl.setToolTip(t.output or t.src)
        self.btn_open_out.setEnabled(bool(t.output and os.path.isfile(t.output)))

    def set_mode(self, mode: str):
        self.canvas.mode = mode
        self.slider.setEnabled(mode == "overlay")
        self.canvas.update()

    def on_opacity(self, v: int):
        self.canvas.opacity = v / 100.0
        self.canvas.update()

    def zoom_in(self):
        self.canvas.zoom = min(12.0, self.canvas.zoom * 1.25)
        self.canvas.update()

    def zoom_out(self):
        self.canvas.zoom = max(0.15, self.canvas.zoom / 1.25)
        self.canvas.update()

    def toggle_theme(self):
        self.canvas.dark = not self.canvas.dark
        self.btn_theme.setText("浅色底" if self.canvas.dark else "深色底")
        self.canvas.update()

    # ---------------- Actions ----------------
    def show_context_menu(self, pos):
        row = self.table.currentRow()
        if row < 0:
            return
        t = self.tasks[row]
        menu = QMenu(self)
        if t.output and os.path.isfile(t.output):
            a = menu.addAction("打开结果文件")
            a.triggered.connect(lambda: self.open_path(t.output))
            a = menu.addAction("打开所在文件夹")
            a.triggered.connect(lambda: self.open_folder(t.output))
        if t.status == STATUS_FAILED:
            a = menu.addAction("重新转换")
            a.triggered.connect(self.retry_selected)
        a = menu.addAction("从列表移除")
        a.triggered.connect(self.remove_selected)
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def retry_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        t = self.tasks[row]
        t.status, t.error, t.detail = STATUS_WAIT, "", ""
        self._color_row(row, STATUS_WAIT)
        self.table.item(row, 2).setText("")
        self._update_run_button()

    def remove_selected(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in rows:
            self.table.removeRow(r)
            del self.tasks[r]
        self.lbl_count.setText(f"{len(self.tasks)} 个文件")
        self.current_row = self.table.currentRow()
        self._update_run_button()

    def clear_done(self):
        for r in range(self.table.rowCount() - 1, -1, -1):
            if self.tasks[r].status == STATUS_DONE:
                self.table.removeRow(r)
                del self.tasks[r]
        self.lbl_count.setText(f"{len(self.tasks)} 个文件")
        self._update_run_button()

    def clear_all(self):
        self.table.setRowCount(0)
        self.tasks.clear()
        self.current_row = -1
        self.lbl_count.setText("0 个文件")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.canvas.clear()
        self.info_lbl.setText("未选择文件")
        self.btn_open_out.setEnabled(False)
        self._set_status("就绪 — 拖入图片或粘贴截图即可开始")
        self._update_run_button()

    def open_selected_output(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.tasks) and self.tasks[row].output:
            self.open_path(self.tasks[row].output)

    @staticmethod
    def open_path(path: str):
        if os.path.isfile(path):
            os.startfile(path)

    @staticmethod
    def open_folder(path: str):
        folder = str(Path(path).parent)
        if os.path.isdir(folder):
            os.startfile(folder)

    def open_last_dir(self):
        outs = [t.output for t in self.tasks if t.output and os.path.isfile(t.output)]
        if outs:
            self.open_folder(outs[-1])
        elif self.rb_custom.isChecked() and self.custom_dir and os.path.isdir(self.custom_dir):
            os.startfile(self.custom_dir)
        else:
            self._set_status("请先完成至少一个转换，或指定输出目录")

    # ---------------- Drag & Drop ----------------
    def _urls_from_event(self, event):
        if not event.mimeData().hasUrls():
            return []
        out = []
        for u in event.mimeData().urls():
            if u.isLocalFile():
                p = u.toLocalFile()
                if os.path.isdir(p):
                    for entry in Path(p).rglob("*"):
                        if entry.is_file() and entry.suffix.lower().lstrip(".") in ALLOWED_EXTS:
                            out.append(str(entry))
                else:
                    out.append(p)
        return out

    def dragEnterEvent(self, event):
        if self._urls_from_event(event):
            event.acceptProposedAction()
            self.drop.set_hover(True)

    def dragMoveEvent(self, event):
        if self._urls_from_event(event):
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.drop.set_hover(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self.drop.set_hover(False)
        paths = self._urls_from_event(event)
        if paths:
            event.acceptProposedAction()
            self.add_files(paths)

    def shutdown(self):
        worker = getattr(self, "worker", None)
        if worker is not None:
            worker.cancel()
        timer = getattr(self, "busy_timer", None)
        if timer is not None:
            timer.stop()
        th = getattr(self, "worker_thread", None)
        if th is not None and th.isRunning():
            th.quit()
            if not th.wait(3000):
                th.terminate()
                th.wait(1000)

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)


class DropZone(QFrame):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("drop")
        self.setProperty("hover", False)
        self.setMinimumHeight(192)
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(6)

        circle = QLabel()
        circle.setFixedSize(56, 56)
        circle.setStyleSheet("background:#eff6ff; border-radius:28px;")
        renderer = QSvgRenderer(CLOUD_SVG.encode("utf-8"))
        pm = QPixmap(30, 30)
        pm.fill(Qt.transparent)
        painter = QPainter(pm)
        renderer.render(painter)
        painter.end()
        circle.setPixmap(pm)
        circle.setAlignment(Qt.AlignCenter)

        main = QLabel("将图像拖放到此处，或点击选择")
        main.setObjectName("h2")
        main.setAlignment(Qt.AlignCenter)
        sub = QLabel("转换立即开始 · 单个文件最大 100 MB · 可粘贴截图")
        sub.setObjectName("muted")
        sub.setAlignment(Qt.AlignCenter)
        lay.addWidget(circle, 0, Qt.AlignCenter)
        lay.addSpacing(4)
        lay.addWidget(main)
        lay.addWidget(sub)
        lay.addSpacing(4)

        badges = QHBoxLayout()
        badges.setAlignment(Qt.AlignCenter)
        badges.setSpacing(4)
        for i, ext in enumerate(["png", "jpg", "jpeg", "webp", "gif", "bmp", "tiff", "avif", "svg", "ico"]):
            b = QLabel(ext)
            b.setObjectName("badge")
            badges.addWidget(b)
        lay.addLayout(badges)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def set_hover(self, on: bool):
        self.setProperty("hover", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)


def run_cli(args: list[str]) -> int:
    """无界面模式: JpgToDwg.exe --cli <file> [--target dwg|dxf] [--out-dir DIR]"""
    targets, out_dir, target = [], "", "dwg"
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--target" and i + 1 < len(args):
            target = args[i + 1].lower()
            i += 2
        elif a == "--out-dir" and i + 1 < len(args):
            out_dir = args[i + 1]
            i += 2
        else:
            targets.append(a)
            i += 1
    if target not in ("dwg", "dxf") or not targets:
        print("用法: JpgToDwg.exe --cli <图片> [--target dwg|dxf] [--out-dir 目录]", file=sys.stderr)
        return 2
    app = QApplication(sys.argv)
    conv = Converter()
    code = 0
    for src in targets:
        try:
            out, meta, _ = conv.convert_one(os.path.abspath(src), target, out_dir)
            print(f"OK: {out} | {summarize_meta(meta, 0)}")
        except Exception as exc:
            print(f"FAIL: {src} — {exc}", file=sys.stderr)
            code = 1
    return code


def main():
    args = sys.argv[1:]
    if args and args[0] == "--cli":
        sys.exit(run_cli(args[1:]))
    app = QApplication(sys.argv)
    app.setApplicationName("JPG → DWG 转换器")
    app.setStyle("Fusion")
    win = MainWindow()
    app.aboutToQuit.connect(win.shutdown)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
