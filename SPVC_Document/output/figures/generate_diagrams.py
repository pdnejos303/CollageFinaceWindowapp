#!/usr/bin/env python3
"""
generate_diagrams.py — High-resolution, 2x supersampled anti-aliased diagram generator
for SPVC Smart Receipt Desktop System graduation report (fig1–fig5).

Fixes all visual & technical defects reported in board posts #5 and #6:
  - Removes redundant dark-navy top banners (Word places captions below each figure)
  - Enlarged crisp Thai typography (Leelawadee UI, verified vowels/tone marks)
  - 2x supersampling + LANCZOS downsampling for smooth ovals, arrows, and corners
  - fig1: 17 indexes, 45 Raster PNGs, 4 exporters inherit BaseFinanceExporter vs standalone Webhook, enforced RBAC & PDPA
  - fig2: Generous whitespace around 5 external entities, zero overlapping boxes/arrows/circle
  - fig3: UML generalization (ADMIN --|> FINANCE) eliminating 8 crossing spiderweb lines, accurate 3-role RBAC
  - fig4: Planar zero-crossing Landscape A4 ER diagram (2800x1650), >=35% enlarged font, 17 indexes, 2 SQL FK vs logical Ref
  - fig5: Enlarged text, panel ข decision pills cleanly placed beside elbow arrows (zero overlap)
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(__file__).resolve().parent

FONT_REG_PATH = r"C:\Windows\Fonts\LeelawUI.ttf"
FONT_BOLD_PATH = r"C:\Windows\Fonts\LeelaUIb.ttf"
if not os.path.exists(FONT_REG_PATH):
    FONT_REG_PATH = r"C:\Windows\Fonts\tahoma.ttf"
if not os.path.exists(FONT_BOLD_PATH):
    FONT_BOLD_PATH = r"C:\Windows\Fonts\tahomabd.ttf"


# ---------------------------------------------------------------------------
# Color Palette (Clean Academic Corporate)
# ---------------------------------------------------------------------------
WHITE = "#FFFFFF"
BG_LIGHT = "#F8FAFC"
NAVY = "#1E3A5F"
NAVY_DARK = "#13294B"
BLUE = "#1D4ED8"
BLUE_LIGHT = "#EFF6FF"
BLUE_BORDER = "#2563EB"
TEAL = "#0F766E"
TEAL_LIGHT = "#F0FDFA"
TEAL_BORDER = "#0D9488"
AMBER = "#B45309"
AMBER_LIGHT = "#FFFBEB"
AMBER_BORDER = "#D97706"
RED = "#B91C1C"
RED_LIGHT = "#FEF2F2"
RED_BORDER = "#DC2626"
SLATE = "#334155"
SLATE_LIGHT = "#F1F5F9"
SLATE_BORDER = "#475569"
PURPLE = "#6D28D9"
PURPLE_LIGHT = "#F5F3FF"
GRAY_TEXT = "#475569"
DARK_TEXT = "#0F172A"
BORDER_SUBTLE = "#CBD5E1"


# ---------------------------------------------------------------------------
# 2x Supersampled Anti-Aliased Canvas
# ---------------------------------------------------------------------------
class Canvas:
    def __init__(self, width: int, height: int, scale: int = 2, bg: str = WHITE):
        self.w = width
        self.h = height
        self.s = scale
        self.img = Image.new("RGB", (width * scale, height * scale), bg)
        self.draw = ImageDraw.Draw(self.img)
        self._font_cache: dict[Tuple[int, bool], ImageFont.FreeTypeFont] = {}

    def font(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        key = (size, bold)
        if key not in self._font_cache:
            path = FONT_BOLD_PATH if bold else FONT_REG_PATH
            self._font_cache[key] = ImageFont.truetype(path, int(size * self.s))
        return self._font_cache[key]

    def _sc(self, x: float) -> float:
        return x * self.s

    def _box(self, x1: float, y1: float, x2: float, y2: float) -> List[float]:
        return [x1 * self.s, y1 * self.s, x2 * self.s, y2 * self.s]

    def rounded_rect(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        radius: float = 12,
        fill: Optional[str] = WHITE,
        outline: Optional[str] = BORDER_SUBTLE,
        width: float = 2,
    ) -> None:
        self.draw.rounded_rectangle(
            self._box(x1, y1, x2, y2),
            radius=radius * self.s,
            fill=fill,
            outline=outline,
            width=max(1, int(round(width * self.s))),
        )

    def rect(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        fill: Optional[str] = WHITE,
        outline: Optional[str] = None,
        width: float = 2,
    ) -> None:
        self.draw.rectangle(
            self._box(x1, y1, x2, y2),
            fill=fill,
            outline=outline,
            width=max(1, int(round(width * self.s))) if outline else 0,
        )

    def ellipse(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        fill: Optional[str] = WHITE,
        outline: Optional[str] = BLUE,
        width: float = 2.5,
    ) -> None:
        self.draw.ellipse(
            self._box(x1, y1, x2, y2),
            fill=fill,
            outline=outline,
            width=max(1, int(round(width * self.s))),
        )

    def polygon(
        self,
        pts: Sequence[Tuple[float, float]],
        fill: Optional[str] = WHITE,
        outline: Optional[str] = AMBER,
        width: float = 2.5,
    ) -> None:
        spts = [(x * self.s, y * self.s) for x, y in pts]
        self.draw.polygon(spts, fill=fill)
        if outline:
            for i in range(len(spts)):
                p1 = spts[i]
                p2 = spts[(i + 1) % len(spts)]
                self.draw.line([p1, p2], fill=outline, width=max(1, int(round(width * self.s))))

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        fill: str = SLATE,
        width: float = 2.5,
        dashed: bool = False,
        dash_len: float = 12,
        gap_len: float = 8,
    ) -> None:
        w = max(1, int(round(width * self.s)))
        if not dashed:
            self.draw.line([(x1 * self.s, y1 * self.s), (x2 * self.s, y2 * self.s)], fill=fill, width=w)
            return
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return
        ux, uy = dx / dist, dy / dist
        pos = 0.0
        while pos < dist:
            end = min(pos + dash_len, dist)
            sx, sy = x1 + ux * pos, y1 + uy * pos
            ex, ey = x1 + ux * end, y1 + uy * end
            self.draw.line([(sx * self.s, sy * self.s), (ex * self.s, ey * self.s)], fill=fill, width=w)
            pos += dash_len + gap_len

    def polyline(
        self,
        pts: Sequence[Tuple[float, float]],
        fill: str = SLATE,
        width: float = 2.5,
        dashed: bool = False,
        dash_len: float = 12,
        gap_len: float = 8,
    ) -> None:
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], fill=fill, width=width, dashed=dashed, dash_len=dash_len, gap_len=gap_len)

    def arrow(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        fill: str = BLUE,
        width: float = 3.0,
        head_len: float = 16,
        head_w: float = 10,
        both: bool = False,
        dashed: bool = False,
    ) -> None:
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return
        ux, uy = dx / dist, dy / dist
        sx, sy = (x1 + ux * (head_len * 0.75), y1 + uy * (head_len * 0.75)) if both else (x1, y1)
        ex, ey = x2 - ux * (head_len * 0.75), y2 - uy * (head_len * 0.75)
        self.line(sx, sy, ex, ey, fill=fill, width=width, dashed=dashed)
        self._arrowhead(x2, y2, ux, uy, fill, head_len, head_w)
        if both:
            self._arrowhead(x1, y1, -ux, -uy, fill, head_len, head_w)

    def _arrowhead(
        self,
        tx: float,
        ty: float,
        ux: float,
        uy: float,
        fill: str,
        head_len: float,
        head_w: float,
        hollow: bool = False,
        outline_w: float = 2.5,
    ) -> None:
        px, py = -uy, ux
        bx, by = tx - ux * head_len, ty - uy * head_len
        p1 = (tx, ty)
        p2 = (bx + px * head_w, by + py * head_w)
        p3 = (bx - px * head_w, by - py * head_w)
        if hollow:
            self.polygon([p1, p2, p3], fill=WHITE, outline=fill, width=outline_w)
        else:
            self.draw.polygon([(x * self.s, y * self.s) for x, y in (p1, p2, p3)], fill=fill)

    def generalization_arrow(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        fill: str = NAVY,
        width: float = 3.0,
        head_len: float = 22,
        head_w: float = 14,
    ) -> None:
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        ux, uy = dx / dist, dy / dist
        ex, ey = x2 - ux * head_len, y2 - uy * head_len
        self.line(x1, y1, ex, ey, fill=fill, width=width)
        self._arrowhead(x2, y2, ux, uy, fill, head_len, head_w, hollow=True, outline_w=width)

    def dashed_rect(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        outline: str = AMBER_BORDER,
        width: float = 2.0,
        dash_len: float = 10,
        gap_len: float = 7,
    ) -> None:
        self.line(x1, y1, x2, y1, fill=outline, width=width, dashed=True, dash_len=dash_len, gap_len=gap_len)
        self.line(x2, y1, x2, y2, fill=outline, width=width, dashed=True, dash_len=dash_len, gap_len=gap_len)
        self.line(x2, y2, x1, y2, fill=outline, width=width, dashed=True, dash_len=dash_len, gap_len=gap_len)
        self.line(x1, y2, x1, y1, fill=outline, width=width, dashed=True, dash_len=dash_len, gap_len=gap_len)

    def text_size(self, text: str, size: int, bold: bool = False) -> Tuple[float, float]:
        f = self.font(size, bold)
        bbox = self.draw.textbbox((0, 0), text, font=f)
        return (bbox[2] - bbox[0]) / self.s, (bbox[3] - bbox[1]) / self.s

    def text(
        self,
        x: float,
        y: float,
        text: str,
        size: int = 24,
        bold: bool = False,
        fill: str = DARK_TEXT,
        anchor: str = "la",
    ) -> None:
        f = self.font(size, bold)
        self.draw.text((x * self.s, y * self.s), text, font=f, fill=fill, anchor=anchor)

    def text_multiline_centered(
        self,
        cx: float,
        cy: float,
        lines: Sequence[Tuple[str, int, bool, str]],
        line_gap: float = 8,
    ) -> None:
        """Draw multi-line text with per-line (text, size, bold, color) centered around (cx, cy)."""
        heights = []
        for txt, sz, bd, _ in lines:
            # Use consistent line height from font metrics so Thai tone marks never shift baseline
            heights.append(sz * 1.32)
        total_h = sum(heights) + line_gap * max(0, len(lines) - 1)
        cur_y = cy - total_h / 2.0
        for (txt, sz, bd, col), lh in zip(lines, heights):
            self.text(cx, cur_y + lh / 2.0, txt, size=sz, bold=bd, fill=col, anchor="mm")
            cur_y += lh + line_gap

    def badge(
        self,
        cx: float,
        cy: float,
        label: str,
        size: int = 18,
        bold: bool = True,
        fg: str = WHITE,
        bg: str = BLUE,
        outline: Optional[str] = None,
        pad_x: float = 12,
        pad_y: float = 6,
    ) -> None:
        tw, th = self.text_size(label, size, bold)
        w = max(tw + pad_x * 2, size * 1.6)
        h = max(th + pad_y * 2, size * 1.5)
        self.rounded_rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, radius=h / 2, fill=bg, outline=outline or bg, width=2)
        self.text(cx, cy, label, size=size, bold=bold, fill=fg, anchor="mm")

    def parallelogram(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        skew: float = 28,
        fill: Optional[str] = WHITE,
        outline: Optional[str] = "#9673A6",
        width: float = 2.5,
    ) -> None:
        pts = [
            (x1 + skew, y1),
            (x2, y1),
            (x2 - skew, y2),
            (x1, y2),
        ]
        self.polygon(pts, fill=fill, outline=outline, width=width)

    def ortho_arrow(
        self,
        pts: Sequence[Tuple[float, float]],
        fill: str = "#333333",
        width: float = 2.8,
        head_len: float = 14,
        head_w: float = 8,
        dashed: bool = False,
    ) -> None:
        if len(pts) < 2:
            return
        if len(pts) > 2:
            self.polyline(pts[:-1], fill=fill, width=width, dashed=dashed)
        x1, y1 = pts[-2]
        x2, y2 = pts[-1]
        self.arrow(x1, y1, x2, y2, fill=fill, width=width, head_len=head_len, head_w=head_w, dashed=dashed)

    def crows_foot(
        self,
        x: float,
        y: float,
        direction: str,
        kind: str,
        color: str = SLATE,
        width: float = 2.6,
    ) -> None:
        """
        Draw Information Engineering (Crow's Foot) cardinality notation at entity boundary (x, y).
        direction: 'R' (line enters box from left, pointing right), 'L' (pointing left),
                   'D' (pointing down), 'U' (pointing up).
        kind: '1' (||), 'N' (|<), '0..N' (o<).
        """
        dx, dy = {"R": (1, 0), "L": (-1, 0), "D": (0, 1), "U": (0, -1)}[direction]
        px, py = -dy, dx  # perpendicular unit vector
        foot_len = 16.0
        foot_spread = 11.0
        tick_h = 10.0

        if kind == "1":
            # Two perpendicular bars at dist 9 and 17 back from boundary
            for d in (9.0, 17.0):
                bx, by = x - dx * d, y - dy * d
                self.line(bx - px * tick_h, by - py * tick_h, bx + px * tick_h, by + py * tick_h, fill=color, width=width)
        elif kind == "N":
            # Crow's foot (3 prongs touching boundary) + mandatory bar at dist 20
            fx, fy = x - dx * foot_len, y - dy * foot_len
            self.line(fx, fy, x + px * foot_spread, y + py * foot_spread, fill=color, width=width)
            self.line(fx, fy, x - px * foot_spread, y - py * foot_spread, fill=color, width=width)
            self.line(fx, fy, x, y, fill=color, width=width)
            bx, by = x - dx * 21.0, y - dy * 21.0
            self.line(bx - px * tick_h, by - py * tick_h, bx + px * tick_h, by + py * tick_h, fill=color, width=width)
        elif kind == "0..N":
            # Crow's foot (3 prongs touching boundary) + optional circle at dist 23
            fx, fy = x - dx * foot_len, y - dy * foot_len
            self.line(fx, fy, x + px * foot_spread, y + py * foot_spread, fill=color, width=width)
            self.line(fx, fy, x - px * foot_spread, y - py * foot_spread, fill=color, width=width)
            self.line(fx, fy, x, y, fill=color, width=width)
            cx0, cy0 = x - dx * 24.0, y - dy * 24.0
            r = 6.5
            self.ellipse(cx0 - r, cy0 - r, cx0 + r, cy0 + r, fill=WHITE, outline=color, width=width)

    def save(self, path: Path) -> Tuple[int, int]:
        out = self.img.resize((self.w, self.h), Image.Resampling.LANCZOS)
        out.save(path, format="PNG", dpi=(300, 300), optimize=True)
        return self.w, self.h


# ===========================================================================
# FIGURE 1: 4-Layer System Architecture (No Top Banner, Huge Crisp Text)
# ===========================================================================
def build_fig1() -> Path:
    c = Canvas(2200, 1520, scale=2, bg=WHITE)

    # Top Application Controller bar
    c.rounded_rect(40, 28, 2160, 136, radius=14, fill=BLUE_LIGHT, outline=NAVY, width=3)
    c.text_multiline_centered(
        1100,
        82,
        [
            ("จุดเริ่มต้นและตัวควบคุมหลัก (Application Entry & Controller): main.py", 27, True, NAVY_DARK),
            ("Per-Monitor DPI Awareness  •  Win32 Single-Instance Mutex (SPVC_SmartReceipt_Mutex)  •  Setup Wizard  •  Enforced 3-Role RBAC", 21, False, SLATE),
        ],
        line_gap=6,
    )
    c.arrow(1100, 136, 1100, 178, fill=NAVY, width=4, head_len=16, head_w=10)

    def draw_layer_shell(y1: int, y2: int, badge_color: str, layer_lines: List[str], header_title: str) -> int:
        c.rounded_rect(40, y1, 2160, y2, radius=16, fill=WHITE, outline=badge_color, width=3.5)
        # Left colored vertical tab
        c.rounded_rect(40, y1, 310, y2, radius=16, fill=badge_color, outline=badge_color, width=2)
        c.rect(280, y1 + 2, 310, y2 - 2, fill=badge_color)
        c.text_multiline_centered(
            175,
            (y1 + y2) / 2,
            [(ln, 26 if i == 0 else 22, i == 0, WHITE) for i, ln in enumerate(layer_lines)],
            line_gap=6,
        )
        # Layer header title
        c.text(1235, y1 + 30, header_title, size=25, bold=True, fill=DARK_TEXT, anchor="mm")
        return y1 + 58

    # --- LAYER 1: Presentation Layer (2x3 grid of big readable cards) ---
    ly1_top = draw_layer_shell(
        180, 560, BLUE,
        ["ชั้นที่ 1", "Presentation", "Layer (ui/)"],
        "ส่วนติดต่อผู้ใช้งานเดสก์ท็อป (CustomTkinter 6.0 + ttk.Treeview • Pure Flat 0-Radius Theme)",
    )
    l1_cards = [
        ("Login & Setup Wizard", "login_window.py • setup_wizard.py", "เข้าสู่ระบบ 3 บทบาท (ADMIN/FINANCE/AUDITOR)"),
        ("Executive Dashboard", "dashboard_view.py", "การ์ด KPI 5 ตัวชี้วัด • ตัวกรอง • ส่งออก Excel"),
        ("Smart Receipt POS (3 โหมด)", "pos_view.py", "ปกติกรอกมือ / ยกห้องยืดหยุ่น / แอดวานซ์"),
        ("Batch Classroom & อศท.28", "batch_class_view.py • course_registration_view.py", "นำเข้า Excel/CSV ยกห้อง + ใบลงทะเบียนรายวิชา"),
        ("Students & PDPA Masking", "students_view.py", "CRUD นักศึกษา • เลื่อนชั้นปี • ปกปิดเลขบัตร ปชช."),
        ("Register, Gallery & Settings", "receipt_register / gallery / settings / tutorial", "RBAC Soft-Void • คลังภาพ PNG • สอนใช้ 10 ขั้น"),
    ]
    cw, ch = 588, 146
    gx, gy = 18, 16
    x0, y0 = 335, ly1_top
    for idx, (title, sub, desc) in enumerate(l1_cards):
        col = idx % 3
        row = idx // 3
        x1 = x0 + col * (cw + gx)
        y1 = y0 + row * (ch + gy)
        c.rounded_rect(x1, y1, x1 + cw, y1 + ch, radius=10, fill=WHITE, outline=BLUE_BORDER, width=2)
        c.rounded_rect(x1, y1, x1 + cw, y1 + 42, radius=10, fill=BLUE_LIGHT, outline=BLUE_BORDER, width=1.5)
        c.rect(x1 + 2, y1 + 30, x1 + cw - 2, y1 + 42, fill=BLUE_LIGHT)
        c.line(x1, y1 + 42, x1 + cw, y1 + 42, fill=BLUE_BORDER, width=1.5)
        c.text(x1 + cw / 2, y1 + 21, title, size=22, bold=True, fill=NAVY_DARK, anchor="mm")
        c.text_multiline_centered(
            x1 + cw / 2,
            y1 + 94,
            [
                (sub, 19, True, BLUE),
                (desc, 19, False, DARK_TEXT),
            ],
            line_gap=6,
        )

    c.arrow(1100, 560, 1100, 610, fill=TEAL, width=4, both=True, head_len=14, head_w=9)

    # --- LAYER 2: Domain & Security ---
    ly2_top = draw_layer_shell(
        612, 868, TEAL,
        ["ชั้นที่ 2", "Domain &", "Security (core/)"],
        "ชั้นตรรกะทางธุรกิจ ความมั่นคงปลอดภัย และคลังภาพ (Business Logic, Enforced RBAC & PDPA)",
    )
    l2_cards = [
        ("DatabaseManager", "core/database.py", "CRUD • Atomic Batch Tx\nรายภาคเรียน & เลื่อนชั้นปี"),
        ("SecurityManager (RBAC)", "core/security.py", "PBKDF2-SHA256 (120k)\nRBAC 3 บทบาท • PDPA Masking"),
        ("Audit SHA-256 Chain", "verify_audit_integrity()", "ลูกโซ่แฮช 24 หลักป้องกันแก้ไข\nบันทึกทุกธุรกรรม & Soft-Void"),
        ("Config, Backup & Gallery", "config.py • receipt_gallery.py", "คำอ่านบาทไทย • สำรอง .db/.zip\nสแกน/จับคู่ภาพใบเสร็จอัตโนมัติ"),
    ]
    cw2, ch2 = 436, 174
    gx2 = 19
    for i, (title, sub, desc) in enumerate(l2_cards):
        x1 = 335 + i * (cw2 + gx2)
        y1 = ly2_top
        c.rounded_rect(x1, y1, x1 + cw2, y1 + ch2, radius=10, fill=WHITE, outline=TEAL_BORDER, width=2)
        c.rounded_rect(x1, y1, x1 + cw2, y1 + 44, radius=10, fill=TEAL_LIGHT, outline=TEAL_BORDER, width=1.5)
        c.rect(x1 + 2, y1 + 32, x1 + cw2 - 2, y1 + 44, fill=TEAL_LIGHT)
        c.line(x1, y1 + 44, x1 + cw2, y1 + 44, fill=TEAL_BORDER, width=1.5)
        c.text(x1 + cw2 / 2, y1 + 22, title, size=22, bold=True, fill=TEAL, anchor="mm")
        dlines = desc.split("\n")
        c.text_multiline_centered(
            x1 + cw2 / 2,
            y1 + 109,
            [(sub, 19, True, NAVY)] + [(dl, 19, False, DARK_TEXT) for dl in dlines],
            line_gap=6,
        )

    c.arrow(1100, 868, 1100, 918, fill=AMBER, width=4, both=True, head_len=14, head_w=9)

    # --- LAYER 3: Export & Integration (4 inherit BaseFinanceExporter + 1 standalone Webhook) ---
    ly3_top = draw_layer_shell(
        916, 1212, AMBER,
        ["ชั้นที่ 3", "Export &", "Integration"],
        "ชั้นส่งออกเอกสารทางการและการแจ้งเตือนภายนอก (exporters/)",
    )
    # Dashed grouping box around the 4 BaseFinanceExporter subclasses (clear gap below title)
    grp_x1, grp_y1, grp_x2, grp_y2 = 332, ly3_top + 16, 1735, 1196
    c.dashed_rect(grp_x1, grp_y1, grp_x2, grp_y2, outline=AMBER_BORDER, width=2.2, dash_len=10, gap_len=6)
    c.badge(1033, grp_y1, "4 ตัวส่งออกเอกสาร สืบทอดจาก BaseFinanceExporter", size=18, bold=True, fg=WHITE, bg=AMBER, pad_x=16, pad_y=4)

    doc_exporters = [
        ("PDF Exporter", "pdf_exporter.py", "FPDF2 + TH Sarabun\nตราครุฑ CLASSIC/MODERN"),
        ("Word Exporter", "docx_exporter.py", "python-docx (.docx)\nใบเสร็จ / อศท.28 / ปิดยอดวัน"),
        ("Excel Exporter", "excel_exporter.py", "OpenPyXL รายงาน & KPI\nStreaming >5,000 แถว"),
        ("Image Exporter", "image_exporter.py", "Pillow A4 150-DPI PNG\nตราประทับ VOID สีแดง"),
    ]
    ew, eh = 332, 160
    egx = 16
    for i, (title, sub, desc) in enumerate(doc_exporters):
        x1 = 346 + i * (ew + egx)
        y1 = grp_y1 + 26
        c.rounded_rect(x1, y1, x1 + ew, y1 + eh, radius=10, fill=WHITE, outline=AMBER_BORDER, width=2)
        c.rounded_rect(x1, y1, x1 + ew, y1 + 40, radius=10, fill=AMBER_LIGHT, outline=AMBER_BORDER, width=1.5)
        c.rect(x1 + 2, y1 + 28, x1 + ew - 2, y1 + 40, fill=AMBER_LIGHT)
        c.line(x1, y1 + 40, x1 + ew, y1 + 40, fill=AMBER_BORDER, width=1.5)
        c.text(x1 + ew / 2, y1 + 20, title, size=21, bold=True, fill=AMBER, anchor="mm")
        dlines = desc.split("\n")
        c.text_multiline_centered(
            x1 + ew / 2,
            y1 + 100,
            [(sub, 18, True, NAVY)] + [(dl, 18, False, DARK_TEXT) for dl in dlines],
            line_gap=5,
        )

    # Standalone Async HTTP Dispatcher (NOT inheriting BaseFinanceExporter)
    wx1, wy1, wx2, wy2 = 1756, ly3_top + 16, 2138, 1196
    c.rounded_rect(wx1, wy1, wx2, wy2, radius=12, fill=RED_LIGHT, outline=RED_BORDER, width=2.5)
    c.badge((wx1 + wx2) / 2, wy1, "Standalone Async HTTP", size=18, bold=True, fg=WHITE, bg=RED, pad_x=14, pad_y=4)
    c.text_multiline_centered(
        (wx1 + wx2) / 2,
        (wy1 + wy2) / 2 + 8,
        [
            ("FinanceWebhookDispatcher", 21, True, RED),
            ("webhook_exporter.py", 18, True, NAVY),
            ("ไม่สืบทอด BaseFinanceExporter", 18, True, RED),
            ("Daemon Thread HTTP POST", 18, False, DARK_TEXT),
            ("LINE / Discord / n8n", 18, False, DARK_TEXT),
        ],
        line_gap=5,
    )

    c.arrow(1100, 1212, 1100, 1252, fill=NAVY, width=4, both=True, head_len=14, head_w=9)

    # --- LAYER 4: Storage & Packaging ---
    ly4_top = draw_layer_shell(
        1254, 1496, NAVY,
        ["ชั้นที่ 4", "Storage &", "Packaging"],
        "ชั้นจัดเก็บข้อมูลถาวร ทรัพยากร และชุดติดตั้ง (Local Persistence, Assets & Windows Installer)",
    )
    l4_cards = [
        ("SQLite 3 WAL (ACID)", "data/college_finance.db", "11 ตาราง • 17 ดัชนี • 2 SQL FK\nCache 64 MB • PRAGMA FK ON"),
        ("Config & Backups", "config.json • data/backups/", "สำรอง .db / .zip • data/evidence/\nบันทึก error_log.txt อัตโนมัติ"),
        ("Bundled Assets", "data/garuda_emblem.png", "ฟอนต์ THSarabunNew TTF\nui/assets/ (45 Raster PNGs)"),
        ("Windows Deployment", "PyInstaller 6.10 (onedir)", "Inno Setup 6 (x64 Installer)\n%LocalAppData% / Portable Flag"),
    ]
    ch4 = 166
    for i, (title, sub, desc) in enumerate(l4_cards):
        x1 = 335 + i * (cw2 + gx2)
        y1 = ly4_top
        c.rounded_rect(x1, y1, x1 + cw2, y1 + ch4, radius=10, fill=WHITE, outline=NAVY, width=2)
        c.rounded_rect(x1, y1, x1 + cw2, y1 + 42, radius=10, fill=SLATE_LIGHT, outline=NAVY, width=1.5)
        c.rect(x1 + 2, y1 + 30, x1 + cw2 - 2, y1 + 42, fill=SLATE_LIGHT)
        c.line(x1, y1 + 42, x1 + cw2, y1 + 42, fill=NAVY, width=1.5)
        c.text(x1 + cw2 / 2, y1 + 21, title, size=21, bold=True, fill=NAVY_DARK, anchor="mm")
        dlines = desc.split("\n")
        c.text_multiline_centered(
            x1 + cw2 / 2,
            y1 + 104,
            [(sub, 18, True, BLUE)] + [(dl, 18, False, DARK_TEXT) for dl in dlines],
            line_gap=5,
        )

    out = OUT_DIR / "fig1_system_architecture.png"
    c.save(out)
    return out


# ===========================================================================
# FIGURE 2: Context Diagram / DFD Level 0 (Zero Overlapping Labels or Arrows)
# ===========================================================================
def build_fig2() -> Path:
    c = Canvas(2300, 1460, scale=2, bg=WHITE)

    cx, cy, R = 1150, 730, 225

    # External Entity boxes — spread cleanly to edges with generous central whitespace
    def entity_box(x1, y1, x2, y2, fill, border, title, sub):
        c.rounded_rect(x1, y1, x2, y2, radius=16, fill=fill, outline=border, width=4)
        c.text_multiline_centered(
            (x1 + x2) / 2,
            (y1 + y2) / 2,
            [(title, 26, True, DARK_TEXT), (sub, 22, False, SLATE)],
            line_gap=8,
        )

    def flow_label(x1, y1, x2, y2, border, lines):
        c.rounded_rect(x1, y1, x2, y2, radius=12, fill=WHITE, outline=border, width=2.2)
        c.text_multiline_centered(
            (x1 + x2) / 2,
            (y1 + y2) / 2,
            [(ln, 20, False, DARK_TEXT) for ln in lines],
            line_gap=5,
        )

    # Helper: point on circle boundary at angle deg (0=right, 90=down)
    def cpt(deg: float, pad: float = 8) -> Tuple[float, float]:
        rad = math.radians(deg)
        return (cx + (R + pad) * math.cos(rad), cy + (R + pad) * math.sin(rad))

    # 1. Finance Officer (Top-Left)
    entity_box(40, 50, 460, 240, BLUE_LIGHT, BLUE, "เจ้าหน้าที่การเงิน", "(Finance Officer)")
    # Incoming arrow (upper): (460, 110) -> circle top-left
    p_in1 = cpt(-130)
    c.arrow(460, 110, p_in1[0], p_in1[1], fill=BLUE, width=3.5, head_len=16, head_w=10)
    flow_label(610, 32, 1100, 144, BLUE, ["ข้อมูลชำระเงิน, รายชื่อนำเข้า Excel/CSV,", "รายการค่าธรรมเนียม, ข้อมูลลงทะเบียน อศท.28"])
    # Outgoing arrow (lower): circle -> (460, 200)
    p_out1 = cpt(-148)
    c.arrow(p_out1[0], p_out1[1], 460, 200, fill=BLUE, width=3.5, head_len=16, head_w=10)
    # Placed strictly in open whitespace below lower blue arrow and above Mid-Left entity
    flow_label(70, 355, 535, 465, BLUE, ["ใบเสร็จ (.pdf/.docx/.png), รายงานปิดยอดวัน,", "รายงาน Excel, ภาพในคลังใบเสร็จ"])

    # 2. Admin (Mid-Left) — clean horizontal parallel arrows, labels strictly ABOVE and BELOW
    entity_box(40, 630, 460, 830, TEAL_LIGHT, TEAL, "หัวหน้างานการเงิน /", "ผู้ดูแลระบบ (Admin)")
    # Upper arrow rightwards (y=690)
    c.arrow(460, 690, cx - R - 10, 690, fill=TEAL, width=3.5, head_len=16, head_w=10)
    flow_label(480, 560, 895, 668, TEAL, ["ตั้งค่าระบบ/ค่าธรรมเนียม/Dropdown,", "เปิดภาคเรียนใหม่, เลื่อนชั้นปี, คำสั่ง Void/Backup"])
    # Lower arrow leftwards (y=770)
    c.arrow(cx - R - 10, 770, 460, 770, fill=TEAL, width=3.5, head_len=16, head_w=10)
    flow_label(472, 788, 856, 886, TEAL, ["แดชบอร์ด KPI ผู้บริหาร, ไฟล์สำรอง .db/.zip,", "ผลยืนยันการยกเลิกและเลื่อนชั้นปี"])

    # 3. Internal Auditor (Bottom-Left)
    entity_box(40, 1200, 460, 1390, SLATE_LIGHT, SLATE, "ผู้ตรวจสอบภายใน", "(Internal Auditor)")
    # Incoming arrow (upper): (460, 1245) -> circle bottom-left
    p_in3 = cpt(150)
    c.arrow(460, 1245, p_in3[0], p_in3[1], fill=SLATE, width=3.5, head_len=16, head_w=10)
    # Placed strictly in open whitespace ABOVE upper grey arrow and BELOW Mid-Left entity
    flow_label(70, 965, 515, 1075, SLATE, ["คำขอสืบค้นประวัติใบเสร็จ,", "คำสั่งตรวจสอบ SHA-256 Hash Chain"])
    # Outgoing arrow (lower): circle -> (460, 1335)
    p_out3 = cpt(132)
    c.arrow(p_out3[0], p_out3[1], 460, 1335, fill=SLATE, width=3.5, head_len=16, head_w=10)
    flow_label(685, 1280, 1175, 1405, SLATE, ["รายงาน Audit Log, สถานะความสมบูรณ์ฐานข้อมูล,", "ข้อมูลปกปิดส่วนบุคคล (PDPA Masking)"])

    # 4. Student / Payer (Top-Right)
    entity_box(1840, 110, 2260, 300, AMBER_LIGHT, AMBER, "นักศึกษา / ผู้ชำระเงิน", "(Student / Payer)")
    # Incoming arrow (upper): (1840, 165) -> circle top-right
    p_in4 = cpt(-48)
    c.arrow(1840, 165, p_in4[0], p_in4[1], fill=AMBER, width=3.5, head_len=16, head_w=10)
    flow_label(1225, 95, 1665, 208, AMBER, ["รหัสนักศึกษา, การชำระค่าเทอม,", "รายวิชาที่ลงทะเบียนเรียน"])
    # Outgoing arrow (lower): circle -> (1840, 255)
    p_out4 = cpt(-28)
    c.arrow(p_out4[0], p_out4[1], 1840, 255, fill=AMBER, width=3.5, head_len=16, head_w=10)
    # Placed cleanly BELOW lower orange arrow with generous gap
    flow_label(1690, 495, 2210, 608, AMBER, ["ใบเสร็จรับเงินฉบับทางการ (มีตราครุฑ),", "บัตรลงทะเบียนรายวิชา (อศท.28)"])

    # 5. External Webhook Systems (Bottom-Right)
    entity_box(1840, 1160, 2260, 1350, RED_LIGHT, RED, "ระบบแจ้งเตือนภายนอก", "(LINE / Discord / n8n)")
    # Outgoing arrow (upper): circle -> (1840, 1210)
    p_out5 = cpt(30)
    c.arrow(p_out5[0], p_out5[1], 1840, 1210, fill=RED, width=3.5, head_len=16, head_w=10)
    # Placed cleanly ABOVE upper red arrow with generous gap
    flow_label(1690, 815, 2210, 932, RED, ["JSON Alert แจ้งเตือนธุรกรรมอัตโนมัติ", "(ระบุธง is_high_value_alert เมื่อเกินเกณฑ์)"])
    # Incoming arrow (lower): (1840, 1305) -> circle
    p_in5 = cpt(48)
    c.arrow(1840, 1305, p_in5[0], p_in5[1], fill=RED, width=3.5, head_len=16, head_w=10)
    flow_label(1240, 1280, 1715, 1380, RED, ["รหัสตอบกลับสถานะ HTTP (200 OK / Error)"])

    # Central Process Circle (drawn last so border stays ultra-crisp)
    c.ellipse(cx - R, cy - R, cx + R, cy + R, fill=NAVY, outline=BLUE, width=5)
    c.ellipse(cx - R + 12, cy - R + 12, cx + R - 12, cy + R - 12, fill=NAVY, outline="#93C5FD", width=2)
    c.text_multiline_centered(
        cx,
        cy,
        [
            ("0", 38, True, "#93C5FD"),
            ("ระบบออกใบเสร็จรับเงิน", 25, True, WHITE),
            ("ค่าบำรุงการศึกษา", 25, True, WHITE),
            ("วิทยาลัยอาชีวศึกษาสุพรรณบุรี", 23, True, WHITE),
            ("(SPVC Smart Receipt v2.0.0)", 19, False, "#CBD5E1"),
        ],
        line_gap=6,
    )

    out = OUT_DIR / "fig2_context_diagram.png"
    c.save(out)
    return out


# ===========================================================================
# FIGURE 3: Use Case Diagram — Strict UML (Zero UC-to-UC Links, Zero Crossings)
# ===========================================================================
def build_fig3() -> Path:
    c = Canvas(2240, 1540, scale=2, bg=WHITE)

    # System Boundary
    bx1, by1, bx2, by2 = 550, 34, 1690, 1506
    c.rounded_rect(bx1, by1, bx2, by2, radius=16, fill=BG_LIGHT, outline=NAVY, width=3.5)
    c.text(
        (bx1 + bx2) / 2,
        by1 + 36,
        "ขอบเขตระบบ: ระบบออกใบเสร็จรับเงินค่าบำรุงการศึกษา (SPVC Smart Receipt v2.0.0)",
        size=24,
        bold=True,
        fill=NAVY_DARK,
        anchor="mm",
    )

    # 9 Use Cases — concise 2-line labels inside classic proportional UML ellipses
    # STRICT UML: Zero conversational/direct links between Use Cases!
    use_cases = [
        ("UC1: เข้าสู่ระบบ & ตั้งค่าเริ่มต้น", "(Login / Setup Wizard)", BLUE, BLUE_LIGHT),
        ("UC2: ดูแดชบอร์ดภาพรวมการเงิน", "และส่งออกรายงาน Excel KPI", BLUE, BLUE_LIGHT),
        ("UC3: ออกใบเสร็จรับเงินรายบุคคล", "3 โหมด & แม่แบบ CLASSIC / MODERN", BLUE, BLUE_LIGHT),
        ("UC4: จัดใบเสร็จยกห้องเรียน (Batch)", "และนำเข้าข้อมูลจาก Excel / CSV", BLUE, BLUE_LIGHT),
        ("UC5: จัดทำและพิมพ์บัตรลงทะเบียน", "รายวิชาประจำภาคเรียน (อศท.28)", BLUE, BLUE_LIGHT),
        ("UC6: จัดการฐานข้อมูลนักศึกษา", "(PDPA Masking), เปิดภาค & เลื่อนชั้นปี", BLUE, BLUE_LIGHT),
        ("UC7: สืบค้นประวัติใบเสร็จ พิมพ์ซ้ำ", "รายงานปิดยอดวัน & คลังภาพใบเสร็จ", BLUE, BLUE_LIGHT),
        ("UC8: ตรวจสอบประวัติ Audit Log", "และยืนยันลูกโซ่ SHA-256 Hash Chain", BLUE, BLUE_LIGHT),
        ("UC9: ยกเลิกใบเสร็จ (Soft-Void)", "ตั้งค่าระบบ, ค่าธรรมเนียม & สำรอง/กู้คืน", AMBER, AMBER_LIGHT),
    ]

    uc_cx = 1120
    uc_rx = 395
    uc_ry = 54
    uc_ys = [152 + i * 155 for i in range(9)]

    # Draw Stick Figure Helper (Standard UML Actor)
    def draw_actor(ax: float, ay: float, color: str, lines: List[Tuple[str, int, bool, str]]):
        c.ellipse(ax - 26, ay - 84, ax + 26, ay - 32, fill=WHITE, outline=color, width=3.8)
        c.line(ax, ay - 32, ax, ay + 34, fill=color, width=3.8)
        c.line(ax - 42, ay - 8, ax + 42, ay - 8, fill=color, width=3.8)
        c.line(ax, ay + 34, ax - 34, ay + 90, fill=color, width=3.8)
        c.line(ax, ay + 34, ax + 34, ay + 90, fill=color, width=3.8)
        c.text_multiline_centered(ax, ay + 148, lines, line_gap=5)

    # Actor positions (Left: FINANCE upper, ADMIN lower; Right: AUDITOR)
    fin_x, fin_y = 225, 560
    adm_x, adm_y = 225, 1265
    aud_x, aud_y = 1985, 620

    # --- Plain Solid UML Association Lines (Actor <-> Use Case, NO arrowheads) ---
    # FINANCE -> UC1..UC8 (8 clean fan lines, zero crossings)
    fin_anchor = (fin_x + 76, fin_y)
    for i in range(8):
        c.line(fin_anchor[0], fin_anchor[1], uc_cx - uc_rx, uc_ys[i], fill=BLUE, width=2.8)

    # ADMIN -> UC9 ONLY (clean orthogonal elbow, zero crossings)
    adm_anchor = (adm_x + 76, adm_y + 15)
    c.polyline(
        [adm_anchor, (450, adm_y + 15), (450, uc_ys[8]), (uc_cx - uc_rx, uc_ys[8])],
        fill=AMBER,
        width=3.2,
    )

    # Standard UML Actor Generalization: ADMIN --|> FINANCE (clean hollow triangle, no speech-bubble box)
    c.generalization_arrow(adm_x, adm_y - 102, fin_x, fin_y + 215, fill=NAVY, width=3.0, head_len=22, head_w=13)
    c.text_multiline_centered(
        118,
        968,
        [
            ("«สืบทอดบทบาท»", 18, True, NAVY),
            ("(Inherits UC1–UC8)", 17, False, SLATE),
        ],
        line_gap=4,
    )

    # AUDITOR -> UC1, UC2, UC6 (read-only), UC7, UC8 (5 clean fan lines, zero crossings)
    aud_anchor = (aud_x - 76, aud_y)
    for idx in (0, 1, 5, 6, 7):
        c.line(aud_anchor[0], aud_anchor[1], uc_cx + uc_rx, uc_ys[idx], fill=TEAL, width=2.8)

    # --- Draw Classic Proportional UML Use Case Ovals ---
    for (line1, line2, border_col, fill_col), uy in zip(use_cases, uc_ys):
        c.ellipse(uc_cx - uc_rx, uy - uc_ry, uc_cx + uc_rx, uy + uc_ry, fill=fill_col, outline=border_col, width=3.0)
        c.text_multiline_centered(
            uc_cx,
            uy,
            [
                (line1, 21, True, NAVY_DARK if border_col == BLUE else AMBER),
                (line2, 18, False, DARK_TEXT),
            ],
            line_gap=4,
        )

    # --- Draw Actors ---
    draw_actor(
        fin_x,
        fin_y,
        BLUE,
        [
            ("เจ้าหน้าที่การเงิน", 23, True, DARK_TEXT),
            ("(Role: FINANCE)", 20, True, BLUE),
            ("ออกใบเสร็จ & จัดการนักศึกษา", 18, False, GRAY_TEXT),
        ],
    )
    draw_actor(
        adm_x,
        adm_y,
        NAVY_DARK,
        [
            ("ผู้ดูแลระบบ / หัวหน้างานการเงิน", 22, True, DARK_TEXT),
            ("(Role: ADMIN)", 20, True, AMBER),
            ("สิทธิ์ครบทุกโมดูล + Void/Settings", 18, False, GRAY_TEXT),
        ],
    )
    draw_actor(
        aud_x,
        aud_y,
        TEAL,
        [
            ("ผู้ตรวจสอบภายใน", 23, True, DARK_TEXT),
            ("(Role: AUDITOR)", 20, True, TEAL),
            ("ตรวจสอบแบบอ่านอย่างเดียว", 18, False, GRAY_TEXT),
        ],
    )

    # Legend Box (bottom-right outside system boundary)
    lx1, ly1, lx2, ly2 = 1735, 1185, 2205, 1500
    c.rounded_rect(lx1, ly1, lx2, ly2, radius=12, fill=WHITE, outline=BORDER_SUBTLE, width=2.5)
    c.text(lx1 + 22, ly1 + 28, "คำอธิบายสัญลักษณ์ (UML Use Case)", size=20, bold=True, fill=NAVY_DARK, anchor="lm")
    c.generalization_arrow(lx1 + 25, ly1 + 82, lx1 + 100, ly1 + 82, fill=NAVY, width=2.8, head_len=16, head_w=10)
    c.text(lx1 + 115, ly1 + 82, "Actor Generalization (ADMIN สืบทอด FINANCE)", size=17, fill=DARK_TEXT, anchor="lm")
    c.line(lx1 + 25, ly1 + 132, lx1 + 100, ly1 + 132, fill=BLUE, width=3.0)
    c.text(lx1 + 115, ly1 + 132, "Association: FINANCE (UC1–UC8)", size=17, fill=DARK_TEXT, anchor="lm")
    c.line(lx1 + 25, ly1 + 182, lx1 + 100, ly1 + 182, fill=AMBER, width=3.2)
    c.text(lx1 + 115, ly1 + 182, "Association: เฉพาะ ADMIN (UC9)", size=17, fill=DARK_TEXT, anchor="lm")
    c.line(lx1 + 25, ly1 + 232, lx1 + 100, ly1 + 232, fill=TEAL, width=3.0)
    c.text(lx1 + 115, ly1 + 232, "Association: AUDITOR (อ่านอย่างเดียว)", size=17, fill=DARK_TEXT, anchor="lm")
    c.text(lx1 + 22, ly1 + 282, "* ไม่มีเส้นเชื่อมโยงโดยตรงระหว่าง Use Case", size=16, bold=True, fill=SLATE, anchor="lm")

    out = OUT_DIR / "fig3_use_case_diagram.png"
    c.save(out)
    return out


# ===========================================================================
# FIGURE 4: ER Diagram — Planar Zero-Crossing Landscape A4 + Crow's Foot (1:N / 1:0..N)
# ===========================================================================
def build_fig4() -> Path:
    c = Canvas(2800, 1720, scale=2, bg=WHITE)

    def draw_table(
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        header_bg: str,
        title: str,
        rows: List[Tuple[str, str]],
    ) -> None:
        c.rounded_rect(x1, y1, x2, y2, radius=10, fill=WHITE, outline=header_bg, width=3)
        hh = 52
        c.rounded_rect(x1, y1, x2, y1 + hh, radius=10, fill=header_bg, outline=header_bg, width=2)
        c.rect(x1 + 2, y1 + hh - 12, x2 - 2, y1 + hh, fill=header_bg)
        c.text((x1 + x2) / 2, y1 + hh / 2, title, size=23, bold=True, fill=WHITE, anchor="mm")

        avail_h = (y2 - y1) - hh - 16
        step = min(35.0, avail_h / max(len(rows), 1))
        cur_y = y1 + hh + 10 + step / 2
        for tag, col_txt in rows:
            tx = x1 + 16
            if tag == "PK":
                c.text(tx, cur_y, "PK", size=20, bold=True, fill=RED, anchor="lm")
                c.text(tx + 44, cur_y, col_txt, size=20, bold=True, fill=DARK_TEXT, anchor="lm")
            elif tag == "FK":
                c.text(tx, cur_y, "FK", size=20, bold=True, fill=BLUE, anchor="lm")
                c.text(tx + 44, cur_y, col_txt, size=20, bold=True, fill=BLUE, anchor="lm")
            elif tag == "UQ":
                c.text(tx, cur_y, "UQ", size=20, bold=True, fill=AMBER, anchor="lm")
                c.text(tx + 44, cur_y, col_txt, size=20, bold=False, fill=DARK_TEXT, anchor="lm")
            elif tag == "REF":
                c.text(tx, cur_y, "Ref", size=19, bold=True, fill=TEAL, anchor="lm")
                c.text(tx + 44, cur_y, col_txt, size=20, bold=False, fill=TEAL, anchor="lm")
            else:
                c.text(tx, cur_y, col_txt, size=20, bold=False, fill=SLATE, anchor="lm")
            cur_y += step

    # --- Planar 4x3 Grid Coordinates (Generous Gutters: 150-160px, ZERO crossings!) ---
    # Row 1 (y >= 100 so top corridor y=42 is completely open)
    T_TERMS = (40, 100, 620, 385)         # Col 1 Row 1
    T_STU   = (770, 100, 1390, 625)       # Col 2 Row 1
    T_RCP   = (1550, 100, 2170, 675)      # Col 3 Row 1
    T_ITEMS = (2320, 100, 2760, 505)      # Col 4 Row 1

    # Row 2
    T_OPTS  = (40, 600, 620, 885)         # Col 1 Row 2 (Standalone lookup)
    T_ENRL  = (770, 755, 1390, 1145)      # Col 2 Row 2
    T_USERS = (1550, 805, 2170, 1105)     # Col 3 Row 2
    T_FEES  = (2320, 645, 2760, 1075)     # Col 4 Row 2

    # Row 3
    T_CRSE  = (40, 1165, 620, 1535)       # Col 1 Row 3
    T_REG   = (770, 1245, 1390, 1535)     # Col 2 Row 3
    T_AUDIT = (1550, 1205, 2170, 1535)    # Col 3 Row 3

    # --- Draw All 10 Relationships FIRST with Real Crow's Foot + Explicit Cardinality ---
    # 1) SQL FK #1: students (1) ===< (N) student_enrollments [CASCADE]
    c.line(1080, T_STU[3], 1080, T_ENRL[1], fill=BLUE, width=4.2)
    c.crows_foot(1080, T_STU[3], "U", "1", BLUE, width=3.0)
    c.crows_foot(1080, T_ENRL[1], "D", "N", BLUE, width=3.0)
    c.badge(1235, 690, "SQL FK  1 : N  (CASCADE)", size=17, fg=BLUE, bg=BLUE_LIGHT, outline=BLUE, pad_x=10, pad_y=3)

    # 2) SQL FK #2: receipts (1) ===< (N) receipt_items [CASCADE]
    c.line(T_RCP[2], 295, T_ITEMS[0], 295, fill=TEAL, width=4.2)
    c.crows_foot(T_RCP[2], 295, "L", "1", TEAL, width=3.0)
    c.crows_foot(T_ITEMS[0], 295, "R", "N", TEAL, width=3.0)
    c.badge(2245, 248, "SQL FK  1 : N", size=16, fg=TEAL, bg=TEAL_LIGHT, outline=TEAL, pad_x=8, pad_y=2)
    c.badge(2245, 340, "CASCADE", size=15, fg=TEAL, bg=TEAL_LIGHT, outline=TEAL, pad_x=8, pad_y=2)

    # 3) Logical Ref: students (1) ---o< (0..N) receipts
    c.line(T_STU[2], 295, T_RCP[0], 295, fill=SLATE, width=3.0, dashed=True)
    c.crows_foot(T_STU[2], 295, "L", "1", SLATE, width=2.6)
    c.crows_foot(T_RCP[0], 295, "R", "0..N", SLATE, width=2.6)
    c.badge(1470, 250, "Ref: student_id", size=16, fg=SLATE, bg=SLATE_LIGHT, outline=SLATE, pad_x=8, pad_y=2)
    c.badge(1470, 338, "1 : 0..N", size=16, fg=SLATE, bg=WHITE, outline=SLATE, pad_x=8, pad_y=2)

    # 4) Logical Ref: academic_terms (1) ---< (N) student_enrollments (Gutter 1-2 x=695)
    c.polyline([(T_TERMS[2], 310), (695, 310), (695, 950), (T_ENRL[0], 950)], fill=AMBER, width=3.0, dashed=True)
    c.crows_foot(T_TERMS[2], 310, "L", "1", AMBER, width=2.6)
    c.crows_foot(T_ENRL[0], 950, "R", "N", AMBER, width=2.6)
    c.badge(695, 485, "Ref: term", size=16, fg=AMBER, bg=AMBER_LIGHT, outline=AMBER, pad_x=8, pad_y=2)
    c.badge(695, 530, "1 : N", size=16, fg=AMBER, bg=WHITE, outline=AMBER, pad_x=8, pad_y=2)

    # 5) Logical Ref: academic_terms (1) ---< (N) receipts (Top Corridor y=42)
    c.polyline([(330, T_TERMS[1]), (330, 42), (1860, 42), (1860, T_RCP[1])], fill=AMBER, width=3.0, dashed=True)
    c.crows_foot(330, T_TERMS[1], "D", "1", AMBER, width=2.6)
    c.crows_foot(1860, T_RCP[1], "D", "N", AMBER, width=2.6)
    c.badge(1095, 42, "Ref: term_code   (1 : N)", size=18, fg=AMBER, bg=AMBER_LIGHT, outline=AMBER, pad_x=14, pad_y=4)

    # 6) Logical Ref: students (1) ---o< (0..N) student_course_registrations (Gutter 2-3 x=1470)
    c.polyline([(T_STU[2], 565), (1470, 565), (1470, 1390), (T_REG[2], 1390)], fill=PURPLE, width=3.0, dashed=True)
    c.crows_foot(T_STU[2], 565, "L", "1", PURPLE, width=2.6)
    c.crows_foot(T_REG[2], 1390, "L", "0..N", PURPLE, width=2.6)
    c.badge(1470, 960, "Ref: stu_code", size=15, fg=PURPLE, bg=PURPLE_LIGHT, outline=PURPLE, pad_x=7, pad_y=2)
    c.badge(1470, 1005, "1 : 0..N", size=16, fg=PURPLE, bg=WHITE, outline=PURPLE, pad_x=8, pad_y=2)

    # 7) Logical Ref: course_catalog (1) ---o< (0..N) student_course_registrations (Row 3)
    c.line(T_CRSE[2], 1390, T_REG[0], 1390, fill=PURPLE, width=3.0, dashed=True)
    c.crows_foot(T_CRSE[2], 1390, "L", "1", PURPLE, width=2.6)
    c.crows_foot(T_REG[0], 1390, "R", "0..N", PURPLE, width=2.6)
    c.badge(695, 1344, "Ref: course", size=16, fg=PURPLE, bg=PURPLE_LIGHT, outline=PURPLE, pad_x=8, pad_y=2)
    c.badge(695, 1435, "1 : 0..N", size=16, fg=PURPLE, bg=WHITE, outline=PURPLE, pad_x=8, pad_y=2)

    # 8) Logical Ref: users (1) ---o< (0..N) receipts (Col 3 vertical)
    c.line(1860, T_USERS[1], 1860, T_RCP[3], fill=SLATE, width=3.0, dashed=True)
    c.crows_foot(1860, T_USERS[1], "D", "1", SLATE, width=2.6)
    c.crows_foot(1860, T_RCP[3], "U", "0..N", SLATE, width=2.6)
    c.badge(2020, 740, "Ref: cashier  (1 : 0..N)", size=16, fg=SLATE, bg=SLATE_LIGHT, outline=SLATE, pad_x=9, pad_y=3)

    # 9) Logical Ref: users (1) ---o< (0..N) audit_logs (Col 3 vertical)
    c.line(1860, T_USERS[3], 1860, T_AUDIT[1], fill=RED, width=3.0, dashed=True)
    c.crows_foot(1860, T_USERS[3], "U", "1", RED, width=2.6)
    c.crows_foot(1860, T_AUDIT[1], "D", "0..N", RED, width=2.6)
    c.badge(2015, 1155, "Ref: actor  (1 : 0..N)", size=16, fg=RED, bg=RED_LIGHT, outline=RED, pad_x=9, pad_y=3)

    # 10) Logical Ref: fee_catalog (1) ---o< (0..N) receipt_items (Col 4 vertical)
    c.line(2540, T_FEES[1], 2540, T_ITEMS[3], fill=TEAL, width=3.0, dashed=True)
    c.crows_foot(2540, T_FEES[1], "D", "1", TEAL, width=2.6)
    c.crows_foot(2540, T_ITEMS[3], "U", "0..N", TEAL, width=2.6)
    c.badge(2395, 575, "Ref: fee_code  (1 : 0..N)", size=16, fg=TEAL, bg=TEAL_LIGHT, outline=TEAL, pad_x=8, pad_y=3)

    # --- Draw All 11 Real SQLite Tables ---
    draw_table(
        *T_TERMS, AMBER, "academic_terms (ภาคเรียน)",
        [
            ("PK", "id (INTEGER)"),
            ("UQ", "term_code (TEXT)"),
            ("", "term_name (TEXT)"),
            ("", "academic_year (TEXT)"),
            ("", "is_current (INTEGER)"),
            ("", "created_at (TEXT)"),
        ],
    )
    draw_table(
        *T_STU, NAVY, "students (ทะเบียนนักศึกษา — 17 คอลัมน์)",
        [
            ("PK", "id (INTEGER)"),
            ("UQ", "student_code (TEXT)"),
            ("", "full_name, citizen_id (PDPA)"),
            ("", "education_level, class_group"),
            ("", "faculty, major, year_level"),
            ("", "scholarship_type, phone"),
            ("", "registered_credits (INT)"),
            ("", "total_fee, paid_amount (REAL)"),
            ("", "status (PAID / PARTIAL / UNPAID)"),
            ("", "academic_status (ACTIVE / GRAD)"),
            ("", "graduated_year (TEXT)"),
        ],
    )
    draw_table(
        *T_RCP, NAVY_DARK, "receipts (หัวใบเสร็จรับเงิน — 28 คอลัมน์)",
        [
            ("PK", "id (INTEGER)"),
            ("UQ", "receipt_no (TEXT)"),
            ("", "book_no, receipt_date"),
            ("REF", "term_code, student_id, student_code"),
            ("", "snapshot_student_name"),
            ("", "snapshot_education_level, class_group"),
            ("", "snapshot_department, major"),
            ("", "subtotal, discount, net_total_amount"),
            ("", "amount_text_th, payment_method, ref"),
            ("REF", "cashier_username, name, position"),
            ("", "status (ISSUED / VOIDED), printed_count"),
            ("", "void_reason, voided_at, voided_by"),
            ("", "evidence_path, remark"),
        ],
    )
    draw_table(
        *T_ITEMS, TEAL, "receipt_items (รายการในใบเสร็จ)",
        [
            ("PK", "id (INTEGER)"),
            ("FK", "receipt_id (ON DELETE CASCADE)"),
            ("", "line_no (INTEGER)"),
            ("REF", "fee_code (TEXT)"),
            ("", "curriculum_name (TEXT)"),
            ("", "item_name (TEXT)"),
            ("", "quantity, unit_price (REAL)"),
            ("", "discount, line_total (REAL)"),
        ],
    )
    draw_table(
        *T_OPTS, SLATE, "master_options (Dropdown 6 หมวด)",
        [
            ("PK", "id (INTEGER)"),
            ("UQ", "category (TEXT)"),
            ("UQ", "option_value [UQ(cat,val)]"),
            ("", "sort_order (INTEGER)"),
            ("", "ตารางตัวเลือกอ้างอิงอิสระ (Standalone)"),
        ],
    )
    draw_table(
        *T_ENRL, BLUE, "student_enrollments (ยอดรายภาคเรียน)",
        [
            ("PK", "id (INTEGER)"),
            ("FK", "student_id (ON DELETE CASCADE)"),
            ("REF", "term_code [UQ(student_id, term)]"),
            ("", "registered_credits (INT)"),
            ("", "total_fee, discount_amount (REAL)"),
            ("", "net_fee, paid_amount (REAL)"),
            ("", "balance_amount (REAL)"),
            ("", "payment_status (PAID/PARTIAL/UNPAID)"),
            ("", "note (TEXT)"),
        ],
    )
    draw_table(
        *T_USERS, SLATE, "users (ผู้ใช้งาน & สิทธิ์ RBAC)",
        [
            ("PK", "id (INTEGER)"),
            ("UQ", "username (TEXT)"),
            ("", "password_hash (PBKDF2 120k)"),
            ("", "full_name, position"),
            ("", "role (ADMIN / FINANCE / AUDITOR)"),
            ("", "department, active (INT)"),
        ],
    )
    draw_table(
        *T_FEES, TEAL, "fee_catalog (คลังค่าธรรมเนียม 35)",
        [
            ("PK", "id (INTEGER)"),
            ("UQ", "fee_code (TEXT)"),
            ("", "curriculum_name (6 หมวด)"),
            ("", "fee_name (TEXT)"),
            ("", "calc_type (FIXED / PER_CREDIT)"),
            ("", "default_credits, default_price"),
            ("", "education_level, sort_order"),
            ("", "is_waivable_15yr, is_active"),
        ],
    )
    draw_table(
        *T_CRSE, PURPLE, "course_catalog (คลังรายวิชา 11)",
        [
            ("PK", "id (INTEGER)"),
            ("UQ", "course_code (TEXT)"),
            ("", "course_name (TEXT)"),
            ("", "theory_hours, practice_hours"),
            ("", "credits (INTEGER)"),
            ("", "major, class_level"),
            ("", "sort_order (INTEGER)"),
        ],
    )
    draw_table(
        *T_REG, PURPLE, "student_course_registrations (อศท.28)",
        [
            ("PK", "id (INTEGER)"),
            ("REF", "student_code, term_code"),
            ("", "line_no (INTEGER)"),
            ("REF", "course_code, course_name"),
            ("", "theory_hours, practice_hours"),
            ("", "credits (INTEGER)"),
        ],
    )
    draw_table(
        *T_AUDIT, RED, "audit_logs (ลูกโซ่ตรวจสอบ SHA-256)",
        [
            ("PK", "id (INTEGER)"),
            ("", "timestamp (TEXT)"),
            ("REF", "actor, role (TEXT)"),
            ("", "action, target (TEXT)"),
            ("", "detail (TEXT)"),
            ("", "prev_hash (SHA-256 24-char)"),
            ("", "curr_hash (SHA-256 24-char)"),
        ],
    )

    # Col 4 Row 3: Schema Summary Card
    sx1, sy1, sx2, sy2 = 2320, 1165, 2760, 1535
    c.rounded_rect(sx1, sy1, sx2, sy2, radius=10, fill=BG_LIGHT, outline=NAVY, width=2.5)
    c.rounded_rect(sx1, sy1, sx2, sy1 + 48, radius=10, fill=NAVY, outline=NAVY, width=2)
    c.rect(sx1 + 2, sy1 + 36, sx2 - 2, sy1 + 48, fill=NAVY)
    c.text((sx1 + sx2) / 2, sy1 + 24, "สรุปโครงสร้าง SQLite WAL", size=21, bold=True, fill=WHITE, anchor="mm")
    summary_lines = [
        ("• ตารางข้อมูลทั้งหมด: 11 ตาราง", 20, True, DARK_TEXT),
        ("• ดัชนีสืบค้น (INDEX): 17 ดัชนี", 20, True, BLUE),
        ("• SQL FOREIGN KEY จริง: 2 คู่", 19, True, TEAL),
        ("  (enrollments -> students, items -> receipts)", 16, False, SLATE),
        ("• Logical Ref ระดับแอป: 8 คู่", 19, False, DARK_TEXT),
        ("• PRAGMA: WAL, FK=ON, Cache 64MB", 18, False, SLATE),
        ("• UNIQUE Constraints: 8 ข้อจำกัด", 18, False, SLATE),
    ]
    cy_s = sy1 + 76
    for txt, sz, bd, col in summary_lines:
        c.text(sx1 + 18, cy_s, txt, size=sz, bold=bd, fill=col, anchor="lm")
        cy_s += 42

    # Bottom Crow's Foot & Relationship Legend Bar
    ly1, ly2 = 1585, 1690
    c.rounded_rect(40, ly1, 2760, ly2, radius=12, fill=SLATE_LIGHT, outline=BORDER_SUBTLE, width=2.2)
    ymid = (ly1 + ly2) / 2

    # Solid SQL FK
    c.line(70, ymid, 145, ymid, fill=BLUE, width=4.2)
    c.text(160, ymid, "เส้นทึบ = SQL FOREIGN KEY (2 คู่ CASCADE)", size=20, bold=True, fill=BLUE, anchor="lm")

    # Dashed Logical Ref
    c.line(680, ymid, 755, ymid, fill=SLATE, width=3.0, dashed=True)
    c.text(770, ymid, "เส้นประ = Logical Reference (8 คู่)", size=20, bold=True, fill=SLATE, anchor="lm")

    # Crow's Foot Symbol: 1 (||)
    c.line(1220, ymid, 1285, ymid, fill=NAVY, width=2.8)
    c.crows_foot(1285, ymid, "R", "1", NAVY, width=2.6)
    c.text(1300, ymid, "หนึ่งเดียว (1)", size=20, bold=True, fill=DARK_TEXT, anchor="lm")

    # Crow's Foot Symbol: 1..N (|<)
    c.line(1485, ymid, 1550, ymid, fill=NAVY, width=2.8)
    c.crows_foot(1550, ymid, "R", "N", NAVY, width=2.6)
    c.text(1568, ymid, "หนึ่งหรือหลาย (1..N)", size=20, bold=True, fill=DARK_TEXT, anchor="lm")

    # Crow's Foot Symbol: 0..N (o<)
    c.line(1835, ymid, 1900, ymid, fill=NAVY, width=2.8)
    c.crows_foot(1900, ymid, "R", "0..N", NAVY, width=2.6)
    c.text(1918, ymid, "ศูนย์หรือหลาย (0..N)", size=20, bold=True, fill=DARK_TEXT, anchor="lm")

    # Key tags
    c.text(2205, ymid, "PK = Primary Key  |  FK = Foreign Key  |  UQ = Unique", size=19, bold=True, fill=NAVY_DARK, anchor="lm")

    out = OUT_DIR / "fig4_er_diagram.png"
    c.save(out)
    return out


# ===========================================================================
# FIGURE 5: Standard draw.io-Style Flowchart (ISO 5807 Shapes + Orthogonal Routing)
# ===========================================================================
def build_fig5() -> Path:
    c = Canvas(2360, 1580, scale=2, bg=WHITE)

    # draw.io standard crisp palette
    DIO_TERM_FILL, DIO_TERM_LINE = "#D5E8D4", "#82B366"   # Green: Terminator (Start / End)
    DIO_PROC_FILL, DIO_PROC_LINE = "#DAE8FC", "#6C8EBF"   # Blue: Process (Rectangle)
    DIO_IO_FILL,   DIO_IO_LINE   = "#E1D5E7", "#9673A6"   # Purple: Input / Output (Parallelogram)
    DIO_DEC_FILL,  DIO_DEC_LINE  = "#FFF2CC", "#D6B656"   # Yellow: Decision (Diamond)
    DIO_ERR_FILL,  DIO_ERR_LINE  = "#F8CECC", "#B85450"   # Red: Error / Reject / Alert
    DIO_CONN = "#333333"                                   # Crisp draw.io dark-charcoal connectors

    def draw_terminator(cx: float, y1: float, y2: float, w: float, label: str) -> None:
        r = (y2 - y1) / 2.0
        c.rounded_rect(cx - w / 2, y1, cx + w / 2, y2, radius=r, fill=DIO_TERM_FILL, outline=DIO_TERM_LINE, width=2.8)
        c.text(cx, (y1 + y2) / 2, label, size=22, bold=True, fill=DARK_TEXT, anchor="mm")

    def draw_io(cx: float, y1: float, y2: float, w: float, lines: List[Tuple[str, int, bool, str]],
                fill: str = DIO_IO_FILL, outline: str = DIO_IO_LINE, skew: float = 26) -> None:
        c.parallelogram(cx - w / 2, y1, cx + w / 2, y2, skew=skew, fill=fill, outline=outline, width=2.6)
        c.text_multiline_centered(cx, (y1 + y2) / 2, lines, line_gap=5)

    def draw_process(cx: float, y1: float, y2: float, w: float, lines: List[Tuple[str, int, bool, str]],
                     fill: str = DIO_PROC_FILL, outline: str = DIO_PROC_LINE) -> None:
        c.rect(cx - w / 2, y1, cx + w / 2, y2, fill=fill, outline=outline, width=2.6)
        c.text_multiline_centered(cx, (y1 + y2) / 2, lines, line_gap=5)

    def draw_decision(cx: float, cy: float, rx: float, ry: float, lines: List[Tuple[str, int, bool, str]]) -> None:
        pts = [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]
        c.polygon(pts, fill=DIO_DEC_FILL, outline=DIO_DEC_LINE, width=2.8)
        c.text_multiline_centered(cx, cy, lines, line_gap=4)

    def branch_tag(cx: float, cy: float, text: str, fg: str, border: str) -> None:
        c.badge(cx, cy, text, size=18, bold=True, fg=fg, bg=WHITE, outline=border, pad_x=10, pad_y=3)

    # =======================================================================
    # PANEL ก (Left): Receipt Issuance Flowchart (POS / Batch)
    # =======================================================================
    c.rect(30, 26, 1235, 1450, fill=WHITE, outline="#94A3B8", width=2.2)
    c.rect(30, 26, 1235, 80, fill="#F1F5F9", outline="#94A3B8", width=2.2)
    c.text(632, 53, "ก. ผังงานกระบวนการออกใบเสร็จรับเงิน (POS / Batch Classroom)", size=24, bold=True, fill=NAVY_DARK, anchor="mm")

    cx1 = 490
    # 1. Start (Terminator)
    draw_terminator(cx1, 108, 168, 360, "เริ่มต้น (เข้าสู่หน้า POS / Batch)")
    c.ortho_arrow([(cx1, 168), (cx1, 224)], fill=DIO_CONN)

    # 2. Input (Parallelogram)
    draw_io(
        cx1, 224, 320, 740,
        [
            ("รับข้อมูลนักศึกษา / นำเข้า Excel-CSV", 21, True, DARK_TEXT),
            ("และเลือกรายการค่าธรรมเนียมการศึกษา", 19, False, SLATE),
        ],
    )
    c.ortho_arrow([(cx1, 320), (cx1, 368)], fill=DIO_CONN)

    # 3. Process (Rectangle)
    draw_process(
        cx1, 368, 464, 700,
        [
            ("คำนวณยอดรวมและส่วนลด (gross - discount)", 21, True, DARK_TEXT),
            ("แปลงยอดเงินเป็นคำอ่านบาทไทย (thai_baht_text)", 19, False, SLATE),
        ],
    )
    c.ortho_arrow([(cx1, 464), (cx1, 514)], fill=DIO_CONN)

    # 4. Decision (Diamond)
    d1_cy, d1_rx, d1_ry = 602, 235, 88
    draw_decision(
        cx1, d1_cy, d1_rx, d1_ry,
        [
            ("เลขที่ใบเสร็จถูกต้อง?", 21, True, DARK_TEXT),
            ("(ไม่ว่าง / ไม่ซ้ำ / ไม่เกินช่วง)", 18, False, SLATE),
        ],
    )

    # Branch "ไม่ใช่ (No)" -> Error I/O Box -> orthogonal loop back above Input
    err_cx = 1020
    c.ortho_arrow([(cx1 + d1_rx, d1_cy), (848, d1_cy)], fill=RED, width=2.8)
    branch_tag(790, d1_cy - 30, "ไม่ใช่ (No)", RED, RED)
    draw_io(
        err_cx, 540, 664, 365,
        [
            ("แสดง ReceiptNumberError", 19, True, RED),
            ("แนะนำเลขถัดไป / รีเซ็ตเลขที่", 18, False, DARK_TEXT),
            ("(Resolution Dialog)", 17, False, SLATE),
        ],
        fill=DIO_ERR_FILL,
        outline=DIO_ERR_LINE,
        skew=22,
    )
    # Orthogonal return loop cleanly back to main flow ABOVE Step 2 (y=196)
    c.ortho_arrow([(err_cx, 540), (err_cx, 196), (cx1 + 4, 196)], fill=RED, width=2.6)

    # Branch "ใช่ (Yes)" -> Down to Process (Atomic Transaction)
    c.ortho_arrow([(cx1, d1_cy + d1_ry), (cx1, 752)], fill=TEAL, width=2.8)
    branch_tag(cx1 - 85, 720, "ใช่ (Yes)", TEAL, TEAL)

    # 5. Process (Rectangle): SQLite WAL Atomic Transaction
    draw_process(
        cx1, 752, 890, 740,
        [
            ("บันทึก Atomic Transaction ใน SQLite 3 (WAL)", 21, True, DARK_TEXT),
            ("• บันทึก receipts (Snapshot) + receipt_items", 19, False, SLATE),
            ("• อัปเดตยอด student_enrollments + ต่อท้าย audit_logs (SHA-256)", 19, False, SLATE),
        ],
    )
    c.ortho_arrow([(cx1, 890), (cx1, 940)], fill=DIO_CONN)

    # 6. Output (Parallelogram): Export Documents & Webhook
    draw_io(
        cx1, 940, 1042, 740,
        [
            ("ส่งออกเอกสารทางการ (.pdf / .docx / .png 150-DPI)", 21, True, DARK_TEXT),
            ("และส่งแจ้งเตือน Webhook แบบ Async (Background Thread)", 19, False, SLATE),
        ],
    )
    c.ortho_arrow([(cx1, 1042), (cx1, 1092)], fill=DIO_CONN)

    # 7. Output (Parallelogram): Gallery Banner & Next Running No
    draw_io(
        cx1, 1092, 1192, 720,
        [
            ("แสดงผลในคลังภาพใบเสร็จ (Receipt Gallery)", 21, True, DARK_TEXT),
            ("และรีเซ็ตฟอร์มพร้อมรันเลขที่ใบเสร็จฉบับถัดไป", 19, False, SLATE),
        ],
    )
    c.ortho_arrow([(cx1, 1192), (cx1, 1254)], fill=DIO_CONN)

    # 8. End (Terminator)
    draw_terminator(cx1, 1254, 1314, 340, "สิ้นสุดการออกใบเสร็จ")

    # =======================================================================
    # PANEL ข (Right): Soft-Void (ADMIN RBAC) & SHA-256 Hash Chain Audit
    # =======================================================================
    c.rect(1265, 26, 2330, 1450, fill=WHITE, outline="#94A3B8", width=2.2)
    c.rect(1265, 26, 2330, 80, fill="#F1F5F9", outline="#94A3B8", width=2.2)
    c.text(1797, 53, "ข. ผังงานการยกเลิกใบเสร็จ (Soft-Void) และตรวจลูกโซ่ SHA-256", size=24, bold=True, fill=NAVY_DARK, anchor="mm")

    cx2 = 1650
    # 1. Start (Terminator)
    draw_terminator(cx2, 108, 168, 370, "เริ่มต้น (ทะเบียนใบเสร็จ / Audit)")
    c.ortho_arrow([(cx2, 168), (cx2, 218)], fill=DIO_CONN)

    # 2. Input (Parallelogram)
    draw_io(
        cx2, 218, 312, 660,
        [
            ("รับคำสั่งยกเลิกใบเสร็จ (Soft-Void)", 21, True, DARK_TEXT),
            ("เลือกใบเสร็จสถานะ ISSUED และระบุสาเหตุยกเลิก", 19, False, SLATE),
        ],
    )
    c.ortho_arrow([(cx2, 312), (cx2, 362)], fill=DIO_CONN)

    # 3. Decision (Diamond): RBAC Check
    d2_cy, d2_rx, d2_ry = 438, 195, 76
    draw_decision(
        cx2, d2_cy, d2_rx, d2_ry,
        [
            ("ตรวจสอบสิทธิ์ RBAC", 20, True, DARK_TEXT),
            ("ผู้ใช้เป็น ADMIN?", 19, False, SLATE),
        ],
    )

    # Branch "ไม่ใช่ (No)" -> Reject Output -> Right Margin Corridor straight to End Terminator
    rej_cx = 2095
    c.ortho_arrow([(cx2 + d2_rx, d2_cy), (1927, d2_cy)], fill=RED, width=2.8)
    branch_tag(1885, d2_cy - 32, "ไม่ใช่", RED, RED)
    draw_io(
        rej_cx, 386, 490, 355,
        [
            ("ปฏิเสธสิทธิ์ (Access Denied)", 19, True, RED),
            ("บล็อก FINANCE / AUDITOR", 18, False, DARK_TEXT),
        ],
        fill=DIO_ERR_FILL,
        outline=DIO_ERR_LINE,
        skew=20,
    )
    # Route cleanly along right margin x=2302 down to End Terminator right side (y=1378)
    c.ortho_arrow([(2262, d2_cy), (2304, d2_cy), (2304, 1378), (cx2 + 170, 1378)], fill=RED, width=2.6)

    # Branch "ใช่ (Yes)" -> Soft-Void Process
    c.ortho_arrow([(cx2, d2_cy + d2_ry), (cx2, 576)], fill=TEAL, width=2.8)
    branch_tag(cx2 - 82, 545, "ใช่ (Yes)", TEAL, TEAL)

    # 4. Process (Rectangle): Soft-Void Update
    draw_process(
        cx2, 576, 706, 670,
        [
            ("อัปเดตสถานะ VOIDED โดยไม่ลบข้อมูล (Soft-Void)", 21, True, DARK_TEXT),
            ("• คืนยอดค้างชำระให้ student_enrollments ภาคเรียนนั้น", 19, False, SLATE),
            ("• สร้างภาพ PNG ตรา 'ยกเลิก (VOID)' + บันทึก audit_logs", 19, False, SLATE),
        ],
    )
    c.ortho_arrow([(cx2, 706), (cx2, 756)], fill=DIO_CONN)

    # 5. Process (Rectangle): Hash Chain Verification
    draw_process(
        cx2, 756, 862, 670,
        [
            ("ตรวจสอบความสมบูรณ์ (verify_audit_integrity)", 21, True, DARK_TEXT),
            ("คำนวณ SHA-256 (24 หลัก) เทียบ curr_hash และ prev_hash", 19, False, SLATE),
        ],
    )
    c.ortho_arrow([(cx2, 862), (cx2, 912)], fill=DIO_CONN)

    # 6. Decision (Diamond): Hash Integrity Check
    d3_cy, d3_rx, d3_ry = 996, 210, 84
    draw_decision(
        cx2, d3_cy, d3_rx, d3_ry,
        [
            ("ค่าแฮชทุกแถวตรงกัน", 20, True, DARK_TEXT),
            ("และลูกโซ่ต่อเนื่องครบถ้วน?", 19, False, SLATE),
        ],
    )

    # Left branch "ใช่ (Yes)" -> OK Output Parallelogram
    ok_cx = 1475
    c.ortho_arrow([(cx2 - d3_rx, d3_cy), (ok_cx, d3_cy), (ok_cx, 1140)], fill=TEAL, width=2.8)
    branch_tag(1420, d3_cy - 32, "ใช่ (Yes)", TEAL, TEAL)
    draw_io(
        ok_cx, 1140, 1248, 370,
        [
            ("แสดงผล: สมบูรณ์ 100%", 20, True, TEAL),
            ("ไม่พบการแก้ไขย้อนหลัง", 18, False, DARK_TEXT),
        ],
        fill=DIO_TERM_FILL,
        outline=DIO_TERM_LINE,
        skew=20,
    )

    # Right branch "ไม่ใช่ (No)" -> Alert Output Parallelogram
    al_cx = 1975
    c.ortho_arrow([(cx2 + d3_rx, d3_cy), (al_cx, d3_cy), (al_cx, 1140)], fill=RED, width=2.8)
    branch_tag(1985, d3_cy - 32, "ไม่ใช่ (No)", RED, RED)
    draw_io(
        al_cx, 1140, 1248, 390,
        [
            ("แจ้งเตือนความผิดปกติ", 20, True, RED),
            ("ระบุ Audit ID ที่ลูกโซ่ขาด", 18, False, DARK_TEXT),
        ],
        fill=DIO_ERR_FILL,
        outline=DIO_ERR_LINE,
        skew=20,
    )

    # Merge both outcomes cleanly via orthogonal collector bar y=1296 -> End Terminator
    c.polyline([(ok_cx, 1248), (ok_cx, 1296), (al_cx, 1296), (al_cx, 1248)], fill=DIO_CONN, width=2.6)
    c.ortho_arrow([(cx2, 1296), (cx2, 1348)], fill=DIO_CONN, width=2.8)

    # 7. End (Terminator)
    draw_terminator(cx2, 1348, 1408, 340, "สิ้นสุดการตรวจสอบ")

    # =======================================================================
    # Bottom Standard Flowchart Symbol Legend Bar (draw.io / ISO 5807)
    # =======================================================================
    ly1, ly2 = 1478, 1554
    c.rect(30, ly1, 2330, ly2, fill="#F8FAFC", outline="#94A3B8", width=2.0)
    ym = (ly1 + ly2) / 2
    c.text(58, ym, "สัญลักษณ์ผังงานมาตรฐาน (ISO 5807 / draw.io):", size=19, bold=True, fill=NAVY_DARK, anchor="lm")

    # 1. Terminator mini
    c.rounded_rect(470, ym - 18, 555, ym + 18, radius=18, fill=DIO_TERM_FILL, outline=DIO_TERM_LINE, width=2.2)
    c.text(568, ym, "เริ่มต้น / สิ้นสุด (Terminator)", size=18, bold=True, fill=DARK_TEXT, anchor="lm")

    # 2. Parallelogram mini
    c.parallelogram(835, ym - 18, 925, ym + 18, skew=14, fill=DIO_IO_FILL, outline=DIO_IO_LINE, width=2.2)
    c.text(938, ym, "รับข้อมูล / แสดงผล (Input / Output)", size=18, bold=True, fill=DARK_TEXT, anchor="lm")

    # 3. Rectangle mini
    c.rect(1268, ym - 18, 1348, ym + 18, fill=DIO_PROC_FILL, outline=DIO_PROC_LINE, width=2.2)
    c.text(1362, ym, "ประมวลผล (Process)", size=18, bold=True, fill=DARK_TEXT, anchor="lm")

    # 4. Diamond mini
    dcx_l = 1605
    c.polygon([(dcx_l, ym - 22), (dcx_l + 36, ym), (dcx_l, ym + 22), (dcx_l - 36, ym)], fill=DIO_DEC_FILL, outline=DIO_DEC_LINE, width=2.2)
    c.text(1655, ym, "การตัดสินใจ (Decision)", size=18, bold=True, fill=DARK_TEXT, anchor="lm")

    # 5. Flow arrow mini
    c.ortho_arrow([(1888, ym), (1958, ym)], fill=DIO_CONN, width=2.6, head_len=12, head_w=7)
    c.text(1972, ym, "ทิศทางการทำงาน (Flow Line)", size=18, bold=True, fill=DARK_TEXT, anchor="lm")

    out = OUT_DIR / "fig5_pos_workflow.png"
    c.save(out)
    return out


def main() -> None:
    builders = [
        ("fig1", build_fig1),
        ("fig2", build_fig2),
        ("fig3", build_fig3),
        ("fig4", build_fig4),
        ("fig5", build_fig5),
    ]
    for name, fn in builders:
        path = fn()
        with Image.open(path) as im:
            print(f"[OK] {name}: {path.name} ({im.size[0]}x{im.size[1]} px, {path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
