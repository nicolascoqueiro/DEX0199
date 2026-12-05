#!/usr/bin/env python3
"""Gerador de arquivos STL binarios do Prototipo 3D DEX0199 v0.3.

Espelha totem_dex0199.scad v0.3 (trilhas fisicas de cabos T1..T7, corredor central 8 mm,
baia 6xAA em Y=90..154 com 18 mm livres atras p/ P4/KCD1, S3_BOX 66x36x26 mm,
abas externas M3 no braco Y=24..72, 3x alcas zip-tie Z1..Z3, moldura superior solida
sob M3, clips internos no painel inclinado recortado em Z >= BASE_H+WALL e porta-caneta stylus).

Usa apenas a biblioteca padrao do Python 3 (zero dependencias externas).
"""

import math
import os
import struct

AQUI = os.path.dirname(os.path.abspath(__file__))
DIR_STL = os.path.join(AQUI, "stl")

# --- Dimensoes principais em mm (espelham totem_dex0199.scad v0.3) ---
BASE_W = 170.0
BASE_D = 175.0
BASE_H = 52.0
WALL = 3.0
CH_WALL = 1.6
CH_H = 5.5

QR_CENTER_X = 76.0
QR_CENTER_Y = 48.0
QR_PAD = 90.0
QR_RIM_H = 3.0
QR_NOTCH_W = 32.0

PEN_X = 15.0
PEN_Y = 34.0
PEN_ID = 10.0
PEN_OD = 16.0
PEN_DEPTH_IN = 26.0
PEN_COLLAR_H = 12.0
TETHER_Y = 60.0

# Baias internas v0.3 (6xAA em Y=90..154 -> 18 mm atras; corredor central 8 mm em X=78..86)
BAT_X, BAT_Y, BAT_W, BAT_D, BAT_GUIDE_H = 8.0, 90.0, 66.0, 60.0, 9.0
PWR_X, PWR_Y, PWR_W, PWR_D = 86.0, 100.0, 54.0, 38.0
RTC_X, RTC_Y, RTC_W, RTC_D = 86.0, 144.0, 40.0, 24.0

PANEL_ANG = -35.0
PANEL_W = 164.0
PANEL_D = 26.0
PANEL_H = 76.0

ARM_BASE_X = 142.0
ARM_BASE_Y = 34.0
ARM_W = 24.0
ARM_D = 28.0
CAM_H = 145.0
S3_W = 66.0
S3_D = 36.0
S3_H = 26.0
LENS_OFFSET_X = 0.0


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


def _interp_z(a, b, z_min):
    dz = b[2] - a[2]
    t = 0.0 if abs(dz) < 1e-12 else (z_min - a[2]) / dz
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), z_min)


def _clip_tri_z_min(tri, z_min):
    """Recorta um triangulo pelo semi-espaco z >= z_min (Sutherland-Hodgman)."""
    pts = list(tri)
    out = []
    for i in range(3):
        cur = pts[i]
        nxt = pts[(i + 1) % 3]
        cur_in = cur[2] >= z_min - 1e-9
        nxt_in = nxt[2] >= z_min - 1e-9
        if cur_in:
            out.append(cur)
        if cur_in != nxt_in:
            out.append(_interp_z(cur, nxt, z_min))
    if len(out) == 3:
        return [(out[0], out[1], out[2])]
    if len(out) == 4:
        return [(out[0], out[1], out[2]), (out[0], out[2], out[3])]
    return []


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
            (x,      y,      z),
            (x + dx, y,      z),
            (x + dx, y + dy, z),
            (x,      y + dy, z),
            (x,      y,      z + dz),
            (x + dx, y,      z + dz),
            (x + dx, y + dy, z + dz),
            (x,      y + dy, z + dz),
        ]
        if rot_x_deg != 0.0:
            v = [_rot_x(pt, rot_x_deg, pivot) for pt in v]

        self.add_quad(v[0], v[3], v[2], v[1])
        self.add_quad(v[4], v[5], v[6], v[7])
        self.add_quad(v[0], v[1], v[5], v[4])
        self.add_quad(v[3], v[7], v[6], v[2])
        self.add_quad(v[0], v[4], v[7], v[3])
        self.add_quad(v[1], v[2], v[6], v[5])

    def clip_z_min(self, z_min):
        novos = []
        for tri in self.tris:
            novos.extend(_clip_tri_z_min(tri, z_min))
        self.tris = novos

    def add_tube(self, cx, cy, z0, h, r_in, r_out, segs=24):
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
            self.add_quad(o0b, o1b, o1t, o0t)
            self.add_quad(i1b, i0b, i0t, i1t)
            self.add_quad(o0t, o1t, i1t, i0t)
            self.add_quad(i0b, i1b, o1b, o0b)

    def add_ziptie(self, x, y, z, vertical=False):
        if not vertical:
            self.add_box(x, y, z, 2.3, 5.5, 6.8)
            self.add_box(x + 7.7, y, z, 2.3, 5.5, 6.8)
            self.add_box(x + 2.3, y, z + 3.8, 5.4, 5.5, 3.0)
        else:
            self.add_box(x, y, z, 5.5, 2.3, 6.8)
            self.add_box(x, y + 7.7, z, 5.5, 2.3, 6.8)
            self.add_box(x, y + 2.3, z + 3.8, 5.5, 5.4, 3.0)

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
            header = b"DEX0199 Prototipo 3D v0.3 - Trilhas T1..T7 (mm)".ljust(80, b" ")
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


def construir_base():
    m = Malha()
    # Piso e paredes externas
    m.add_box(0, 0, 0, BASE_W, BASE_D, WALL)
    m.add_box(0, 0, WALL, WALL, BASE_D, BASE_H - WALL)
    m.add_box(BASE_W - WALL, 0, WALL, WALL, BASE_D, BASE_H - WALL)
    m.add_box(WALL, 0, WALL, BASE_W - 2 * WALL, WALL, BASE_H - WALL)

    # Teto frontal sob berco QR (Y: 3..95) com passagens:
    #   - coldre da caneta (X=10..20, Y=29..39)
    #   - passa-cabo 10x10 mm do mastro S3 (X=149..159, Y=43..53)
    z_top = BASE_H - WALL
    m.add_box(WALL, WALL, z_top, BASE_W - 2 * WALL, 26, WALL)         # Y=3..29
    m.add_box(WALL, 29, z_top, 7, 10, WALL)                           # Y=29..39 esq caneta
    m.add_box(20, 29, z_top, BASE_W - WALL - 20, 10, WALL)            # Y=29..39 dir caneta
    m.add_box(WALL, 39, z_top, BASE_W - 2 * WALL, 4, WALL)            # Y=39..43
    m.add_box(WALL, 43, z_top, 149 - WALL, 10, WALL)                  # Y=43..53 esq passa-cabo T4
    m.add_box(159, 43, z_top, (BASE_W - WALL) - 159, 10, WALL)        # Y=43..53 dir passa-cabo T4
    m.add_box(WALL, 53, z_top, BASE_W - 2 * WALL, 95 - 53, WALL)      # Y=53..95

    # Reforco inferior sob flange externo do braco (Y=24..72, respeitando passa-cabo X=149..159, Y=43..53)
    z_ref = BASE_H - 6.0
    m.add_box(ARM_BASE_X - 4, 24, z_ref, ARM_W + 5, 19, 3.0)          # Y=24..43
    m.add_box(ARM_BASE_X - 4, 53, z_ref, ARM_W + 5, 19, 3.0)          # Y=53..72
    m.add_box(ARM_BASE_X - 4, 43, z_ref, 149 - (ARM_BASE_X - 4), 10, 3.0)
    m.add_box(159, 43, z_ref, (BASE_W - WALL) - 159, 10, 3.0)

    # Batentes do berco QR 90x90 mm + recorte frontal de dedo (32 mm)
    x0 = QR_CENTER_X - QR_PAD / 2.0 - 3.0
    y0 = QR_CENTER_Y - QR_PAD / 2.0 - 3.0
    nx0 = QR_CENTER_X - QR_NOTCH_W / 2.0
    nx1 = QR_CENTER_X + QR_NOTCH_W / 2.0
    m.add_box(x0, y0, BASE_H, nx0 - x0, 3.0, QR_RIM_H)
    m.add_box(nx1, y0, BASE_H, (x0 + QR_PAD + 6.0) - nx1, 3.0, QR_RIM_H)
    m.add_box(x0, y0 + QR_PAD + 3.0, BASE_H, QR_PAD + 6.0, 3.0, QR_RIM_H)
    m.add_box(x0, y0 + 3.0, BASE_H, 3.0, QR_PAD, QR_RIM_H)
    m.add_box(x0 + QR_PAD + 3.0, y0 + 3.0, BASE_H, 3.0, QR_PAD, QR_RIM_H)

    # Porta-caneta stylus (tipo loteria) + dreno Ø3 mm + olhal Ø5 mm
    z_pen_bot = BASE_H - PEN_DEPTH_IN
    m.add_tube(PEN_X, PEN_Y, z_pen_bot, PEN_DEPTH_IN + PEN_COLLAR_H, PEN_ID / 2.0, PEN_OD / 2.0, 24)
    m.add_tube(PEN_X, PEN_Y, z_pen_bot - 3.0, 3.0, 1.5, PEN_OD / 2.0, 24)
    m.add_box(PEN_X - 7.0, TETHER_Y - 4.0, BASE_H, 4.0, 8.0, 12.0)
    m.add_box(PEN_X + 3.0, TETHER_Y - 4.0, BASE_H, 4.0, 8.0, 12.0)
    m.add_box(PEN_X - 3.0, TETHER_Y - 4.0, BASE_H + 8.5, 6.0, 8.0, 3.5)

    # Moldura superior traseira SOLIDA sob os 4 furos M3 (X=14/156, Y=104/158)
    # Abertura de fiacao resultante: X=20..150 (130 mm), Y=108..154 (46 mm)
    m.add_box(WALL, 95, z_top, 17, 80, WALL)                          # esq (X=3..20)
    m.add_box(BASE_W - 20, 95, z_top, 17, 80, WALL)                   # dir (X=150..167)
    m.add_box(20, 95, z_top, BASE_W - 40, 13, WALL)                   # frente (Y=95..108)
    m.add_box(20, 154, z_top, BASE_W - 40, BASE_D - 154, WALL)        # tras (Y=154..175)

    # Guias baia 6xAA (X=8..78, Y=90..154, H=9 mm) com RASGO DE SAIDA 12x7 mm (X=53..65)
    gh = BAT_GUIDE_H
    m.add_box(BAT_X, BAT_Y, WALL, BAT_W + 4, 2, gh)
    m.add_box(BAT_X, BAT_Y + BAT_D + 2, WALL, 53 - BAT_X, 2, gh)      # tras esq
    m.add_box(65, BAT_Y + BAT_D + 2, WALL, (BAT_X + BAT_W + 4) - 65, 2, gh)  # tras dir
    m.add_box(53, BAT_Y + BAT_D + 2, WALL, 12, 2, 2)                  # soleira do rasgo
    m.add_box(BAT_X, BAT_Y + 2, WALL, 2, BAT_D, gh)
    m.add_box(BAT_X + BAT_W + 2, BAT_Y + 2, WALL, 2, BAT_D, gh)

    # 4 suportes placa de energia v0.3 (X=86..140, Y=100..138 -> entre centros 48x32)
    for dx in (0, PWR_W - 6):
        for dy in (0, PWR_D - 6):
            m.add_box(PWR_X + dx, PWR_Y + dy, WALL, 6, 6, 6)

    # Guias modulo RTC DS3231 (X=86..130, Y=144..172)
    m.add_box(RTC_X, RTC_Y, WALL, RTC_W + 4, 2, 6)
    m.add_box(RTC_X, RTC_Y + RTC_D + 2, WALL, RTC_W + 4, 2, 6)

    # --- TRILHAS FISICAS DE CABOS (T1/T2, T3, T5, T7) ---
    m.add_box(84.4, 100, WALL, CH_WALL, 66, CH_H)                     # corredor T1/T2 (X=78..84.4)
    m.add_box(148.9, 53, WALL, CH_WALL, 55, CH_H)                     # T3 esq (S3-5V)
    m.add_box(157.5, 53, WALL, CH_WALL, 65, CH_H)                     # T3 dir (S3-5V)
    m.add_box(140.0, 108, WALL, 10.5, CH_WALL, CH_H)                  # T3 curva inf
    m.add_box(140.0, 118, WALL, 19.1, CH_WALL, CH_H)                  # T3 curva sup
    m.add_box(96.0, 92.5, WALL, 16.0, CH_WALL, CH_H)                  # T5 guia CYD-5V
    m.add_box(130.0, 150.0, WALL, 18.0, CH_WALL, CH_H)                # T7 inf (I2C)
    m.add_box(130.0, 160.0, WALL, 18.0, CH_WALL, CH_H)                # T7 sup (I2C)

    # 3 alcas internas zip-tie (Z1=I2C, Z2=S3-5V, Z3=12V/BAT)
    m.add_ziptie(134.0, 152.8, WALL, vertical=False)                  # Z1
    m.add_ziptie(148.5, 83.0, WALL, vertical=False)                   # Z2
    m.add_ziptie(78.5, 138.0, WALL, vertical=True)                    # Z3

    # Torres M3 traseiras da tampa (Y=166..172, centradas em X=8/162, Z=8/44)
    for px in (5, BASE_W - 11):
        for pz in (5, BASE_H - 11):
            m.add_box(px, BASE_D - WALL - 6, pz, 6, 6, 6)

    return m


def construir_frontal():
    ox, oy, oz = 3.0, 96.5, BASE_H
    piv = (ox, oy, oz + WALL)
    ang = PANEL_ANG

    corpo = Malha()
    corpo.add_box(ox, oy, oz + WALL, PANEL_W, PANEL_D, WALL, ang, piv)
    corpo.add_box(ox, oy, oz + WALL + PANEL_H - WALL, PANEL_W, PANEL_D, WALL, ang, piv)
    corpo.add_box(ox, oy, oz + 2 * WALL, WALL, PANEL_D, PANEL_H - 2 * WALL, ang, piv)
    corpo.add_box(ox + PANEL_W - WALL, oy, oz + 2 * WALL, WALL, PANEL_D, PANEL_H - 2 * WALL, ang, piv)

    # Parede frontal CYD
    corpo.add_box(ox + WALL, oy, oz + 2 * WALL, 100, WALL, 12.5, ang, piv)
    corpo.add_box(ox + WALL, oy, oz + WALL + 60.5, 100, WALL, 12.5, ang, piv)
    corpo.add_box(ox + WALL, oy, oz + WALL + 15.5, 21, WALL, 45.0, ang, piv)
    corpo.add_box(ox + 84, oy, oz + WALL + 15.5, 19, WALL, 45.0, ang, piv)

    # Area NFC (parede 1.6 mm PLA, sem fresta horizontal!) + abertura LED 5.2x5.2
    corpo.add_box(ox + 103, oy, oz + 2 * WALL, PANEL_W - WALL - 103, 1.6, 61.0, ang, piv)
    corpo.add_box(ox + 103, oy, oz + WALL + 69.2, PANEL_W - WALL - 103, 1.6, 3.8, ang, piv)
    corpo.add_box(ox + 103, oy, oz + WALL + 64.0, 22.6, 1.6, 5.2, ang, piv)
    corpo.add_box(ox + 130.8, oy, oz + WALL + 64.0, PANEL_W - WALL - 130.8, 1.6, 5.2, ang, piv)

    # Guias internas PN532 V3 (vao livre 42.5 mm > PCB 42.0 mm)
    corpo.add_box(ox + 105, oy + 1.6, oz + WALL + 15.0, 46.5, 6.0, 2.0, ang, piv)
    corpo.add_box(ox + 105, oy + 1.6, oz + WALL + 59.5, 46.5, 6.0, 2.0, ang, piv)

    # 4 batentes internos CYD (ancorados no fundo do rebaixo Y=WALL-1.2, h=6.2 -> usar M3x6!)
    for dx in (11, 91):
        for dz in (13, 57):
            corpo.add_box(ox + dx, oy + WALL - 1.2, oz + WALL + dz, 6.0, 6.2, 6.0, ang, piv)

    # Clips internos de cabos (T5, T6, T7 — T5 em z=7.0, d=6.0, h=4.5 livre do corte -35° e PCB)
    for cx, cz, cw, cd, ch in (
        (86, 7.0, 10, 6.0, 4.5),
        (98, 8.0, 10, 6.0, 5.0),
        (124, 8.0, 10, 6.0, 5.0),
        (153, 36.0, 7, 8.0, 5.0),
        (153, 58.0, 7, 8.0, 5.0),
    ):
        corpo.add_box(ox + cx, oy + WALL, oz + WALL + cz, cw, cd, 1.8, ang, piv)
        corpo.add_box(ox + cx, oy + WALL + cd - 1.8, oz + WALL + cz, cw, 1.8, ch, ang, piv)

    # Recorta o corpo inclinado em Z >= BASE_H + WALL (espelha intersection() do OpenSCAD)
    corpo.clip_z_min(oz + WALL)

    m = Malha()
    # Flange inferior (Y global 96.5..166.0, folga 0.5 mm do berco QR) com abertura X=20..150, Y=108..154
    m.add_box(ox, oy, oz, PANEL_W, 11.5, WALL)
    m.add_box(ox, oy + 57.5, oz, PANEL_W, 12.0, WALL)
    m.add_box(ox, oy + 11.5, oz, 17, 46, WALL)
    m.add_box(ox + PANEL_W - 17, oy + 11.5, oz, 17, 46, WALL)
    m.merge(corpo)
    return m


def construir_braco():
    m = Malha()
    # Flange com abas externas acessiveis Y=24..72 (32x48 mm, furos M3 em X=146/162, Y=28/68)
    fx0, fy0 = ARM_BASE_X - 4, ARM_BASE_Y - 10
    m.add_box(fx0, fy0, BASE_H, ARM_W + 8, 19, 4)                     # aba frontal (Y=24..43)
    m.add_box(fx0, ARM_BASE_Y + 19, BASE_H, ARM_W + 8, 19, 4)         # aba traseira (Y=53..72)
    m.add_box(fx0, ARM_BASE_Y + 9, BASE_H, 11, 10, 4)                 # lateral esq passa-cabo
    m.add_box(ARM_BASE_X + 17, ARM_BASE_Y + 9, BASE_H, 11, 10, 4)     # lateral dir passa-cabo

    # Coluna vertical oca (Trilha T4: cabos C09/C10)
    z0 = BASE_H + 4
    h_col = CAM_H + 12
    m.add_box(ARM_BASE_X, ARM_BASE_Y, z0, ARM_W, 4, h_col)
    m.add_box(ARM_BASE_X, ARM_BASE_Y + ARM_D - 4, z0, ARM_W, 4, h_col)
    m.add_box(ARM_BASE_X, ARM_BASE_Y + 4, z0, 4, ARM_D - 8, h_col)
    m.add_box(ARM_BASE_X + ARM_W - 4, ARM_BASE_Y + 4, z0, 4, ARM_D - 8, h_col)

    # Braco horizontal ate ESP32-S3 (canaleta T4)
    z_arm = BASE_H + CAM_H
    x_s3_end = QR_CENTER_X + S3_W / 2.0
    span = ARM_BASE_X - x_s3_end
    if span > 0:
        m.add_box(x_s3_end, ARM_BASE_Y, z_arm, span, ARM_D, 4)
        m.add_box(x_s3_end, ARM_BASE_Y, z_arm + 4, span, 4, 12)
        m.add_box(x_s3_end, ARM_BASE_Y + ARM_D - 4, z_arm + 4, span, 4, 12)

    # Alojamento ESP32-S3 ampliado (66x36x26 mm externo / 60x30x23 mm interno)
    sx0 = QR_CENTER_X - S3_W / 2.0
    sy0 = QR_CENTER_Y - S3_D / 2.0
    lx = QR_CENTER_X + LENS_OFFSET_X
    lens_r = 5.0
    m.add_box(sx0, sy0, z_arm, S3_W, (QR_CENTER_Y - lens_r) - sy0, WALL)
    m.add_box(sx0, QR_CENTER_Y + lens_r, z_arm, S3_W, (sy0 + S3_D) - (QR_CENTER_Y + lens_r), WALL)
    m.add_box(sx0, QR_CENTER_Y - lens_r, z_arm, (lx - lens_r) - sx0, 2 * lens_r, WALL)
    m.add_box(lx + lens_r, QR_CENTER_Y - lens_r, z_arm, (sx0 + S3_W) - (lx + lens_r), 2 * lens_r, WALL)

    m.add_box(sx0, sy0, z_arm + WALL, S3_W, WALL, S3_H - WALL)
    m.add_box(sx0, sy0 + S3_D - WALL, z_arm + WALL, S3_W, WALL, S3_H - WALL)
    # Parede esquerda com fenda USB-C 12x8 mm (Y=42..54, Z=z_arm+7..15)
    usb_side = (S3_D - 2 * WALL - 12.0) / 2.0
    m.add_box(sx0, sy0 + WALL, z_arm + WALL, WALL, usb_side, S3_H - WALL)
    m.add_box(sx0, QR_CENTER_Y + 6.0, z_arm + WALL, WALL, usb_side, S3_H - WALL)
    m.add_box(sx0, QR_CENTER_Y - 6.0, z_arm + WALL, WALL, 12.0, 4.0)
    m.add_box(sx0, QR_CENTER_Y - 6.0, z_arm + 15.0, WALL, 12.0, S3_H - 15.0)
    # Parede direita com passagem 10 mm alinhada a T4 (Y=43..53)
    t4_side = (S3_D - 2 * WALL - 10.0) / 2.0
    m.add_box(sx0 + S3_W - WALL, sy0 + WALL, z_arm + WALL, WALL, t4_side, S3_H - WALL)
    m.add_box(sx0 + S3_W - WALL, QR_CENTER_Y + 5.0, z_arm + WALL, WALL, t4_side, S3_H - WALL)
    return m


def construir_tampa():
    m = Malha()
    tx0, ty0, tz0 = WALL + 0.5, BASE_D - WALL, WALL + 0.5
    tw = BASE_W - 2 * WALL - 1.0   # 163.0 mm
    th = BASE_H - 2 * WALL - 1.0   # 45.0 mm

    # Faixas horizontais inferior (Z: 0..10.5) e superior (Z: 34.5..45.0)
    m.add_box(tx0, ty0, tz0, tw, WALL, 10.5)
    m.add_box(tx0, ty0, tz0 + 34.5, tw, WALL, th - 34.5)

    # Metade esquerda (X_local: 0..90) com Jack P4 (18..30, Z=15..27) e KCD1 (46..65.5, Z=14.5..27.5 -> 13 mm!)
    m.add_box(tx0, ty0, tz0 + 10.5, 90.0, WALL, 4.0)                  # Z=10.5..14.5
    m.add_box(tx0, ty0, tz0 + 27.5, 90.0, WALL, 7.0)                  # Z=27.5..34.5
    m.add_box(tx0, ty0, tz0 + 14.5, 18.0, WALL, 13.0)                 # esq P4
    m.add_box(tx0 + 18.0, ty0, tz0 + 14.5, 12.0, WALL, 0.5)           # soleira P4
    m.add_box(tx0 + 18.0, ty0, tz0 + 27.0, 12.0, WALL, 0.5)           # verga P4
    m.add_box(tx0 + 30.0, ty0, tz0 + 14.5, 16.0, WALL, 13.0)          # entre P4 e KCD1
    m.add_box(tx0 + 65.5, ty0, tz0 + 14.5, 90.0 - 65.5, WALL, 13.0)   # entre KCD1 e vent

    # Metade direita (X_local: 90..163) com 5 frestas de ventilacao (4x24 mm, passo 10 mm)
    cur_x = 90.0
    for i in range(5):
        slot_x = 90.0 + i * 10.0
        if slot_x > cur_x:
            m.add_box(tx0 + cur_x, ty0, tz0 + 10.5, slot_x - cur_x, WALL, 24.0)
        cur_x = slot_x + 4.0
    m.add_box(tx0 + cur_x, ty0, tz0 + 10.5, tw - cur_x, WALL, 24.0)
    return m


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


if __name__ == "__main__":
    main()
