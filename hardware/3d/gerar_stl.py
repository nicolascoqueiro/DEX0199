#!/usr/bin/env python3
"""Gerador de arquivos STL binarios e desenho tecnico SVG do Prototipo 3D DEX0199 v0.2.

Usa apenas a biblioteca padrao do Python 3 (zero dependencias externas).
Gera:
  * hardware/3d/stl/01_base_e_berco_qr.stl
  * hardware/3d/stl/02_painel_frontal_cyd_nfc.stl
  * hardware/3d/stl/03_braco_camera_s3.stl
  * hardware/3d/stl/04_tampa_traseira.stl
  * hardware/3d/stl/totem_completo_montado.stl
  * docs/hardware/img/desenho_tecnico_3d.svg
"""

import math
import os
import struct

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
DIR_STL = os.path.join(AQUI, "stl")
PATH_SVG = os.path.join(RAIZ, "docs", "hardware", "img", "desenho_tecnico_3d.svg")

# --- Dimensoes principais em mm (espelham totem_dex0199.scad v0.2) ---
BASE_W = 170.0
BASE_D = 175.0
BASE_H = 52.0       # +6 mm p/ acomodar suporte 6xAA empilhado (3x2 = 29 mm) + caps
WALL = 3.0

QR_CENTER_X = 76.0
QR_CENTER_Y = 48.0
QR_PAD = 90.0
QR_RIM_H = 3.0
QR_NOTCH_W = 32.0   # Recorte frontal de dedo p/ retirar cartoes finos

# Porta-caneta stylus CYD (tipo loteria/banco - aba esquerda)
PEN_X = 15.0
PEN_Y = 34.0
PEN_ID = 10.0
PEN_OD = 16.0
PEN_DEPTH_IN = 26.0
PEN_COLLAR_H = 12.0
TETHER_Y = 60.0

PANEL_ANG = -35.0
PANEL_W = 164.0
PANEL_D = 26.0
PANEL_H = 76.0

ARM_BASE_X = 142.0
ARM_BASE_Y = 34.0
ARM_W = 24.0
ARM_D = 28.0
CAM_H = 145.0
S3_W = 46.0
S3_D = 32.0
S3_H = 24.0


# ---------------------------------------------------------------------------
# Malha 3D simples (composta por prismas solidos sem buracos abertos)
# ---------------------------------------------------------------------------

def _normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    comp = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / comp, ny / comp, nz / comp)


def _rot_x(p, deg, pivot=(0.0, 0.0, 0.0)):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    y = p[1] - pivot[1]
    z = p[2] - pivot[2]
    return (p[0], pivot[1] + y * c - z * s, pivot[2] + y * s + z * c)


class Malha:
    def __init__(self):
        self.tris = []

    def add_quad(self, p0, p1, p2, p3):
        self.tris.append((p0, p1, p2))
        self.tris.append((p0, p2, p3))

    def add_box(self, x, y, z, dx, dy, dz, rot_x_deg=0.0, pivot=(0.0, 0.0, 0.0)):
        if dx <= 0 or dy <= 0 or dz <= 0:
            return
        v = [
            (x,      y,      z),       # 0
            (x + dx, y,      z),       # 1
            (x + dx, y + dy, z),       # 2
            (x,      y + dy, z),       # 3
            (x,      y,      z + dz),  # 4
            (x + dx, y,      z + dz),  # 5
            (x + dx, y + dy, z + dz),  # 6
            (x,      y + dy, z + dz),  # 7
        ]
        if rot_x_deg != 0.0:
            v = [_rot_x(pt, rot_x_deg, pivot) for pt in v]

        self.add_quad(v[0], v[3], v[2], v[1])  # -Z
        self.add_quad(v[4], v[5], v[6], v[7])  # +Z
        self.add_quad(v[0], v[1], v[5], v[4])  # -Y
        self.add_quad(v[3], v[7], v[6], v[2])  # +Y
        self.add_quad(v[0], v[4], v[7], v[3])  # -X
        self.add_quad(v[1], v[2], v[6], v[5])  # +X

    def add_tube(self, cx, cy, z0, h, r_in, r_out, segs=24):
        """Adiciona um tubo cilindrico oco vertical fechado (manifold)."""
        z1 = z0 + h
        for i in range(segs):
            a0 = 2.0 * math.pi * i / segs
            a1 = 2.0 * math.pi * ((i + 1) % segs) / segs
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            o0b = (cx + r_out * c0, cy + r_out * s0, z0)
            o1b = (cx + r_out * c1, cy + r_out * s1, z0)
            o0t = (cx + r_out * c0, cy + r_out * s0, z1)
            o1t = (cx + r_out * c1, cy + r_out * s1, z1)
            i0b = (cx + r_in * c0, cy + r_in * s0, z0)
            i1b = (cx + r_in * c1, cy + r_in * s1, z0)
            i0t = (cx + r_in * c0, cy + r_in * s0, z1)
            i1t = (cx + r_in * c1, cy + r_in * s1, z1)
            self.add_quad(o0b, o1b, o1t, o0t)  # externa
            self.add_quad(i1b, i0b, i0t, i1t)  # interna
            self.add_quad(o0t, o1t, i1t, i0t)  # topo
            self.add_quad(i0b, i1b, o1b, o0b)  # fundo

    def merge(self, outra):
        self.tris.extend(outra.tris)

    def bbox(self):
        xs = [p[0] for t in self.tris for p in t]
        ys = [p[1] for t in self.tris for p in t]
        zs = [p[2] for t in self.tris for p in t]
        return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))

    def salvar_stl(self, caminho):
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, "wb") as f:
            header = b"DEX0199 Prototipo 3D v0.2 (mm)".ljust(80, b" ")
            f.write(header[:80])
            f.write(struct.pack("<I", len(self.tris)))
            for a, b, c in self.tris:
                n = _normal(a, b, c)
                f.write(struct.pack("<12fH", n[0], n[1], n[2],
                                    a[0], a[1], a[2],
                                    b[0], b[1], b[2],
                                    c[0], c[1], c[2], 0))
        x0, x1, y0, y1, z0, z1 = self.bbox()
        print(f"OK {os.path.basename(caminho):32s} | {len(self.tris):4d} tris | "
              f"{x1 - x0:5.1f} x {y1 - y0:5.1f} x {z1 - z0:5.1f} mm")


# ---------------------------------------------------------------------------
# Construcao das 4 pecas (v0.2)
# ---------------------------------------------------------------------------

def construir_base():
    m = Malha()
    # Piso completo
    m.add_box(0, 0, 0, BASE_W, BASE_D, WALL)
    # Paredes esquerda, direita e frente
    m.add_box(0, 0, WALL, WALL, BASE_D, BASE_H - WALL)
    m.add_box(BASE_W - WALL, 0, WALL, WALL, BASE_D, BASE_H - WALL)
    m.add_box(WALL, 0, WALL, BASE_W - 2 * WALL, WALL, BASE_H - WALL)

    # Teto frontal sob o berco QR (Y: 3..95) com abertura 10x10 p/ coldre da caneta (X:10..20, Y:29..39)
    z_top = BASE_H - WALL
    m.add_box(WALL, WALL, z_top, BASE_W - 2 * WALL, 26, WALL)                       # Y: 3..29
    m.add_box(WALL, 39, z_top, BASE_W - 2 * WALL, 95 - 39, WALL)                    # Y: 39..95
    m.add_box(WALL, 29, z_top, 7, 10, WALL)                                         # esq do furo caneta
    m.add_box(20, 29, z_top, BASE_W - WALL - 20, 10, WALL)                          # dir do furo caneta

    # Batentes do berco QR 90x90 mm + recorte frontal de dedo (32 mm em X:60..92)
    x0 = QR_CENTER_X - QR_PAD / 2.0 - 3.0
    y0 = QR_CENTER_Y - QR_PAD / 2.0 - 3.0
    notch_x0 = QR_CENTER_X - QR_NOTCH_W / 2.0
    notch_x1 = QR_CENTER_X + QR_NOTCH_W / 2.0
    m.add_box(x0, y0, BASE_H, notch_x0 - x0, 3.0, QR_RIM_H)                         # frente esq
    m.add_box(notch_x1, y0, BASE_H, (x0 + QR_PAD + 6.0) - notch_x1, 3.0, QR_RIM_H)  # frente dir
    m.add_box(x0, y0 + QR_PAD + 3.0, BASE_H, QR_PAD + 6.0, 3.0, QR_RIM_H)           # tras
    m.add_box(x0, y0 + 3.0, BASE_H, 3.0, QR_PAD, QR_RIM_H)                          # esq
    m.add_box(x0 + QR_PAD + 3.0, y0 + 3.0, BASE_H, 3.0, QR_PAD, QR_RIM_H)           # dir

    # Porta-caneta stylus CYD (tipo loteria): tubo oco Ø10/Ø16 + fundo c/ dreno Ø3
    z_pen_bot = BASE_H - PEN_DEPTH_IN
    m.add_tube(PEN_X, PEN_Y, z_pen_bot, PEN_DEPTH_IN + PEN_COLLAR_H, PEN_ID / 2.0, PEN_OD / 2.0, 24)
    m.add_tube(PEN_X, PEN_Y, z_pen_bot - 3.0, 3.0, 1.5, PEN_OD / 2.0, 24)

    # Olhal / alca anti-perda para cordao espiral da caneta (X=8..22, Y=56..64, Z=52..64)
    m.add_box(PEN_X - 7.0, TETHER_Y - 4.0, BASE_H, 4.0, 8.0, 12.0)                  # pilar esq
    m.add_box(PEN_X + 3.0, TETHER_Y - 4.0, BASE_H, 4.0, 8.0, 12.0)                  # pilar dir
    m.add_box(PEN_X - 3.0, TETHER_Y - 4.0, BASE_H + 8.5, 6.0, 8.0, 3.5)             # travessa sup

    # Moldura superior traseira ao redor da abertura para fiacao (Y: 95..175)
    m.add_box(WALL, 95, z_top, 9, 80, WALL)
    m.add_box(BASE_W - WALL - 9, 95, z_top, 9, 80, WALL)
    m.add_box(WALL + 9, 95, z_top, BASE_W - 2 * WALL - 18, 6, WALL)
    m.add_box(WALL + 9, BASE_D - 8, z_top, BASE_W - 2 * WALL - 18, 8, WALL)

    # Guias da baia de pilhas 6xAA (3x2 empilhado) ou 4xAA (X: 8..78, Y: 102..166, H=12)
    m.add_box(8, 102, WALL, 70, 2, 12)
    m.add_box(8, 164, WALL, 70, 2, 12)
    m.add_box(8, 104, WALL, 2, 60, 12)
    m.add_box(76, 104, WALL, 2, 60, 12)

    # 4 suportes da placa de energia v0.2 (54x38 mm -> entre centros 48x32)
    for dx in (0, 48):
        for dy in (0, 32):
            m.add_box(81 + dx, 100 + dy, WALL, 6, 6, 6)

    # Guias do modulo RTC DS3231 (X: 82..126, Y: 144..172)
    m.add_box(82, 144, WALL, 44, 2, 6)
    m.add_box(82, 170, WALL, 44, 2, 6)

    # 2 alcas internas para abracadeira nylon (alivio de tensao dos cabos)
    for ax, ay in ((138, 158), (144, 88)):
        m.add_box(ax, ay, WALL, 2.5, 6, 6.5)
        m.add_box(ax + 7.5, ay, WALL, 2.5, 6, 6.5)
        m.add_box(ax + 2.5, ay, WALL + 3.5, 5.0, 6, 3.0)

    # Torres M3 traseiras para fixar a tampa
    for px in (4, BASE_W - 10):
        for pz in (4, BASE_H - 10):
            m.add_box(px, BASE_D - 9, pz, 6, 6, 6)

    return m


def construir_frontal():
    m = Malha()
    ox, oy, oz = 3.0, 96.0, BASE_H
    # Flange de base (Y: 96..166, furos M3 alinhados em Y=104 e Y=158)
    m.add_box(ox, oy, oz, PANEL_W, 8, WALL)
    m.add_box(ox, oy + 62, oz, PANEL_W, 8, WALL)
    m.add_box(ox, oy + 8, oz, 10, 54, WALL)
    m.add_box(ox + PANEL_W - 10, oy + 8, oz, 10, 54, WALL)

    piv = (ox, oy, oz + WALL)
    ang = PANEL_ANG

    # Fundo/topo/laterais da caixa inclinada
    m.add_box(ox, oy, oz + WALL, PANEL_W, PANEL_D, WALL, ang, piv)
    m.add_box(ox, oy, oz + WALL + PANEL_H - WALL, PANEL_W, PANEL_D, WALL, ang, piv)
    m.add_box(ox, oy, oz + 2 * WALL, WALL, PANEL_D, PANEL_H - 2 * WALL, ang, piv)
    m.add_box(ox + PANEL_W - WALL, oy, oz + 2 * WALL, WALL, PANEL_D, PANEL_H - 2 * WALL, ang, piv)

    # Parede frontal ao redor da janela CYD (60x45 mm em X:24..84, Z:+15.5..60.5)
    m.add_box(ox + WALL, oy, oz + 2 * WALL, 100, WALL, 12.5, ang, piv)
    m.add_box(ox + WALL, oy, oz + WALL + 60.5, 100, WALL, 12.5, ang, piv)
    m.add_box(ox + WALL, oy, oz + WALL + 15.5, 21, WALL, 45.0, ang, piv)
    m.add_box(ox + 84, oy, oz + WALL + 15.5, 19, WALL, 45.0, ang, piv)

    # Area NFC (direita): parede fina de 1.6 mm PLA + abertura 5.2x5.2 p/ LED energia (z=64..69.2)
    m.add_box(ox + 103, oy, oz + 2 * WALL, PANEL_W - WALL - 103, 1.6, 58.0, ang, piv)
    m.add_box(ox + 103, oy, oz + WALL + 69.2, PANEL_W - WALL - 103, 1.6, 3.8, ang, piv)
    m.add_box(ox + 103, oy, oz + WALL + 64.0, 22.6, 1.6, 5.2, ang, piv)
    m.add_box(ox + 130.8, oy, oz + WALL + 64.0, PANEL_W - WALL - 130.8, 1.6, 5.2, ang, piv)

    # Guias internas PN532 V3 (sem parafusos metalicos perto da antena)
    m.add_box(ox + 105, oy + 1.6, oz + WALL + 13, 45, 7, 2.5, ang, piv)
    m.add_box(ox + 105, oy + 1.6, oz + WALL + 59, 45, 7, 2.5, ang, piv)

    # 4 batentes internos CYD
    for dx in (11, 91):
        for dz in (12, 56):
            m.add_box(ox + dx, oy + WALL, oz + WALL + dz, 5, 5, 5, ang, piv)

    return m


def construir_braco():
    m = Malha()
    fx0, fy0 = ARM_BASE_X - 4, ARM_BASE_Y - 4
    m.add_box(fx0, fy0, BASE_H, ARM_W + 8, 6, 4)
    m.add_box(fx0, fy0 + ARM_D + 2, BASE_H, ARM_W + 8, 6, 4)
    m.add_box(fx0, fy0 + 6, BASE_H, 8, ARM_D - 4, 4)
    m.add_box(fx0 + ARM_W, fy0 + 6, BASE_H, 8, ARM_D - 4, 4)

    # Coluna vertical oca (canaleta interna 5V/GND)
    z0 = BASE_H + 4
    h_col = CAM_H + 12
    m.add_box(ARM_BASE_X, ARM_BASE_Y, z0, ARM_W, 4, h_col)
    m.add_box(ARM_BASE_X, ARM_BASE_Y + ARM_D - 4, z0, ARM_W, 4, h_col)
    m.add_box(ARM_BASE_X, ARM_BASE_Y + 4, z0, 4, ARM_D - 8, h_col)
    m.add_box(ARM_BASE_X + ARM_W - 4, ARM_BASE_Y + 4, z0, 4, ARM_D - 8, h_col)

    # Braco horizontal ate o alojamento da ESP32-S3
    z_arm = BASE_H + CAM_H
    x_s3_end = QR_CENTER_X + S3_W / 2.0
    span = ARM_BASE_X - x_s3_end
    if span > 0:
        m.add_box(x_s3_end, ARM_BASE_Y, z_arm, span, ARM_D, 4)
        m.add_box(x_s3_end, ARM_BASE_Y, z_arm + 4, span, 4, 12)
        m.add_box(x_s3_end, ARM_BASE_Y + ARM_D - 4, z_arm + 4, span, 4, 12)

    # Alojamento superior da ESP32-S3-CAM (centrado em QR_CENTER_X, QR_CENTER_Y)
    sx0 = QR_CENTER_X - S3_W / 2.0
    sy0 = QR_CENTER_Y - S3_D / 2.0
    # Piso com abertura central 12x12 mm p/ lente OV2640
    m.add_box(sx0, sy0, z_arm, S3_W, (S3_D - 12) / 2.0, WALL)
    m.add_box(sx0, QR_CENTER_Y + 6, z_arm, S3_W, (S3_D - 12) / 2.0, WALL)
    m.add_box(sx0, QR_CENTER_Y - 6, z_arm, (S3_W - 12) / 2.0, 12, WALL)
    m.add_box(QR_CENTER_X + 6, QR_CENTER_Y - 6, z_arm, (S3_W - 12) / 2.0, 12, WALL)

    # Paredes frente e tras da caixa S3
    m.add_box(sx0, sy0, z_arm + WALL, S3_W, WALL, S3_H - WALL)
    m.add_box(sx0, sy0 + S3_D - WALL, z_arm + WALL, S3_W, WALL, S3_H - WALL)
    # Parede esquerda com fenda USB-C (12x8 mm em Y: centro+-6, Z: +7..+15)
    m.add_box(sx0, sy0 + WALL, z_arm + WALL, WALL, 7, S3_H - WALL)
    m.add_box(sx0, sy0 + S3_D - WALL - 7, z_arm + WALL, WALL, 7, S3_H - WALL)
    m.add_box(sx0, QR_CENTER_Y - 6, z_arm + WALL, WALL, 12, 4)
    m.add_box(sx0, QR_CENTER_Y - 6, z_arm + 15, WALL, 12, S3_H - 15)
    # Parede direita com abertura para fios vindos do braco
    m.add_box(sx0 + S3_W - WALL, sy0 + WALL, z_arm + WALL, WALL, 6, S3_H - WALL)
    m.add_box(sx0 + S3_W - WALL, sy0 + S3_D - WALL - 6, z_arm + WALL, WALL, 6, S3_H - WALL)
    return m


def construir_tampa():
    m = Malha()
    tx0, ty0, tz0 = WALL + 0.5, BASE_D - WALL, WALL + 0.5
    tw = BASE_W - 2 * WALL - 1.0
    th = BASE_H - 2 * WALL - 1.0   # 45.0 mm na v0.2

    # Recortes: Jack P4 12V (X:+18..+30) e chave KCD1 (X:+46..+65.5)
    m.add_box(tx0, ty0, tz0, tw, WALL, 14)
    m.add_box(tx0, ty0, tz0 + 29, tw, WALL, th - 29)
    m.add_box(tx0, ty0, tz0 + 14, 18, WALL, 15)
    m.add_box(tx0 + 30, ty0, tz0 + 14, 16, WALL, 15)
    m.add_box(tx0 + 65.5, ty0, tz0 + 14, tw - 65.5, WALL, 15)
    return m


def gerar_svg():
    os.makedirs(os.path.dirname(PATH_SVG), exist_ok=True)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 780" width="1180" height="780" font-family="Consolas, monospace">
  <rect width="1180" height="780" fill="#0f172a"/>
  <rect x="16" y="16" width="1148" height="748" fill="none" stroke="#334155" stroke-width="2" rx="8"/>
  <text x="36" y="48" fill="#60a5fa" font-size="22" font-weight="bold">DEX0199 - PROTOTIPO 3D DE BANCADA (v0.2)</text>
  <text x="36" y="70" fill="#94a3b8" font-size="13">Unidades: mm | Base 52 mm (6xAA) | Buck MP1584EN 5.0V | Porta-caneta stylus + ilhos | Parede NFC: 1.6 mm</text>
  <g transform="translate(55, 115)">
    <text x="0" y="-12" fill="#f8fafc" font-size="15" font-weight="bold">VISTA FRONTAL (X vs Z)</text>
    <rect x="0" y="290" width="297.5" height="91" fill="#1e293b" stroke="#60a5fa" stroke-width="2"/>
    <rect x="12" y="269" width="28" height="21" fill="#475569" stroke="#f59e0b" stroke-width="1.5"/>
    <rect x="49" y="284.7" width="168" height="5.3" fill="#334155" stroke="#94a3b8" stroke-width="1.5"/>
    <rect x="5.2" y="181" width="287" height="109" fill="#172554" stroke="#38bdf8" stroke-width="2" rx="4"/>
    <rect x="38" y="202" width="105" height="78.7" fill="#0f172a" stroke="#4ade80" stroke-width="2"/>
    <text x="90" y="238" fill="#4ade80" font-size="12" text-anchor="middle">CYD 2.8"</text>
    <text x="90" y="254" fill="#94a3b8" font-size="10" text-anchor="middle">Janela 60x45</text>
    <rect x="190" y="204" width="77.8" height="73.5" fill="#0f172a" stroke="#f59e0b" stroke-width="2" stroke-dasharray="5,3"/>
    <text x="229" y="236" fill="#fbbf24" font-size="12" text-anchor="middle">NFC</text>
    <text x="229" y="252" fill="#94a3b8" font-size="10" text-anchor="middle">PN532 (1.6mm)</text>
    <circle cx="229" cy="193" r="4.5" fill="#22c55e"/>
    <rect x="248.5" y="18" width="42" height="272" fill="#134e4a" stroke="#2dd4bf" stroke-width="2"/>
    <rect x="93" y="-6" width="155.5" height="42" fill="#134e4a" stroke="#2dd4bf" stroke-width="2"/>
    <rect x="93" y="-6" width="80.5" height="42" fill="#115e59" stroke="#2dd4bf" stroke-width="2"/>
    <circle cx="133" cy="36" r="6" fill="#f87171"/>
    <text x="133" y="19" fill="#ccfbf1" font-size="11" text-anchor="middle">ESP32-S3</text>
    <line x1="133" y1="42" x2="133" y2="284" stroke="#f87171" stroke-width="1.5" stroke-dasharray="4,4"/>
    <text x="142" y="122" fill="#fca5a5" font-size="11">145 mm (foco)</text>
    <text x="149" y="416" fill="#e2e8f0" font-size="12" text-anchor="middle">170 mm (Largura total)</text>
    <text x="322" y="196" fill="#e2e8f0" font-size="12">221 mm</text>
  </g>
  <g transform="translate(36, 565)">
    <rect x="0" y="0" width="1108" height="176" fill="#1e293b" stroke="#334155" stroke-width="1.5" rx="6"/>
    <text x="18" y="26" fill="#60a5fa" font-size="14" font-weight="bold">MEDIDAS v0.2 (VEJA PLANTA COMPLETA 4K EM docs/hardware/img/planta_baixa_2d.png)</text>
    <text x="18" y="52" fill="#e2e8f0" font-size="12">1. 01_base_e_berco_qr.stl       : 170.0 x 175.0 x 64.0 mm  | Base 52 mm + coldre caneta + ilhos cordao + baias 6xAA e energia 54x38</text>
    <text x="18" y="74" fill="#e2e8f0" font-size="12">2. 02_painel_frontal_cyd_nfc.stl: 164.0 x 70.0 x 77.2 mm   | Inclinacao 35°, janela CYD 60x45, parede NFC 1.6 mm, LED 5 mm</text>
    <text x="18" y="96" fill="#e2e8f0" font-size="12">3. 03_braco_camera_s3.stl       : 117.0 x 36.0 x 169.0 mm  | Foco 145 mm, canaleta 10x10, fenda USB-C 12x8</text>
    <text x="18" y="118" fill="#e2e8f0" font-size="12">4. 04_tampa_traseira.stl        : 163.0 x 3.0 x 45.0 mm    | Acesso pilhas/CR2032, P4 12V Ø12, chave KCD1 19.5x13, ventilacao</text>
    <text x="18" y="146" fill="#fbbf24" font-size="12">Energia v0.2: 12V/1.5-2A + Fusivel 2A + D1 || 6xAA + KCD1 + D2 -&gt; Cap 1000uF -&gt; Buck MP1584EN (5.00V) -&gt; Cap 470uF -&gt; CYD + S3</text>
  </g>
</svg>
"""
    with open(PATH_SVG, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"OK {os.path.relpath(PATH_SVG, RAIZ)} ({len(svg)} bytes)")


def main():
    base = construir_base()
    frontal = construir_frontal()
    braco = construir_braco()
    tampa = construir_tampa()

    base.salvar_stl(os.path.join(DIR_STL, "01_base_e_berco_qr.stl"))
    frontal.salvar_stl(os.path.join(DIR_STL, "02_painel_frontal_cyd_nfc.stl"))
    braco.salvar_stl(os.path.join(DIR_STL, "03_braco_camera_s3.stl"))
    tampa.salvar_stl(os.path.join(DIR_STL, "04_tampa_traseira.stl"))

    montado = Malha()
    montado.merge(base)
    montado.merge(frontal)
    montado.merge(braco)
    montado.merge(tampa)
    montado.salvar_stl(os.path.join(DIR_STL, "totem_completo_montado.stl"))

    gerar_svg()


if __name__ == "__main__":
    main()
