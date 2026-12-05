#!/usr/bin/env python3
"""Gerador de arquivos STL binarios e desenho tecnico SVG do Prototipo 3D DEX0199.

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

# --- Dimensoes principais em mm (espelham totem_dex0199.scad) ---
BASE_W = 170.0
BASE_D = 175.0
BASE_H = 46.0
WALL = 3.0

QR_CENTER_X = 76.0
QR_CENTER_Y = 48.0
QR_PAD = 90.0
QR_RIM_H = 3.0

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

        # 6 faces com normais apontando para fora (regra da mao direita)
        self.add_quad(v[0], v[3], v[2], v[1])  # -Z
        self.add_quad(v[4], v[5], v[6], v[7])  # +Z
        self.add_quad(v[0], v[1], v[5], v[4])  # -Y
        self.add_quad(v[3], v[7], v[6], v[2])  # +Y
        self.add_quad(v[0], v[4], v[7], v[3])  # -X
        self.add_quad(v[1], v[2], v[6], v[5])  # +X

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
            header = b"DEX0199 Prototipo 3D v0.1 (mm)".ljust(80, b" ")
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
# Construcao das 4 pecas
# ---------------------------------------------------------------------------

def construir_base():
    m = Malha()
    # Piso completo
    m.add_box(0, 0, 0, BASE_W, BASE_D, WALL)
    # Paredes esquerda, direita e frente
    m.add_box(0, 0, WALL, WALL, BASE_D, BASE_H - WALL)
    m.add_box(BASE_W - WALL, 0, WALL, WALL, BASE_D, BASE_H - WALL)
    m.add_box(WALL, 0, WALL, BASE_W - 2 * WALL, WALL, BASE_H - WALL)

    # Teto frontal sob o berco QR (Y: 3..96)
    m.add_box(WALL, WALL, BASE_H - WALL, BASE_W - 2 * WALL, 95 - WALL, WALL)

    # Batentes do berco QR 90x90 mm (centrado em QR_CENTER)
    x0 = QR_CENTER_X - QR_PAD / 2.0 - 3.0
    y0 = QR_CENTER_Y - QR_PAD / 2.0 - 3.0
    m.add_box(x0, y0, BASE_H, QR_PAD + 6.0, 3.0, QR_RIM_H)                      # frente
    m.add_box(x0, y0 + QR_PAD + 3.0, BASE_H, QR_PAD + 6.0, 3.0, QR_RIM_H)     # tras
    m.add_box(x0, y0 + 3.0, BASE_H, 3.0, QR_PAD, QR_RIM_H)                    # esq
    m.add_box(x0 + QR_PAD + 3.0, y0 + 3.0, BASE_H, 3.0, QR_PAD, QR_RIM_H)     # dir

    # Moldura superior traseira ao redor da abertura para fiação (Y: 95..175)
    m.add_box(WALL, 95, BASE_H - WALL, 9, 80, WALL)
    m.add_box(BASE_W - WALL - 9, 95, BASE_H - WALL, 9, 80, WALL)
    m.add_box(WALL + 9, 95, BASE_H - WALL, BASE_W - 2 * WALL - 18, 6, WALL)
    m.add_box(WALL + 9, BASE_D - 8, BASE_H - WALL, BASE_W - 2 * WALL - 18, 8, WALL)

    # Guias da baia de 4x pilhas AA (X: 8..78, Y: 102..166)
    m.add_box(8, 102, WALL, 70, 2, 10)
    m.add_box(8, 164, WALL, 70, 2, 10)
    m.add_box(8, 104, WALL, 2, 60, 10)
    m.add_box(76, 104, WALL, 2, 60, 10)

    # Suportes da placa Power Failover (Buck + 2x SS34 + Cap)
    for dx in (0, 38):
        for dy in (0, 28):
            m.add_box(84 + dx, 105 + dy, WALL, 6, 6, 6)

    # Guias do modulo RTC DS3231
    m.add_box(82, 144, WALL, 44, 2, 6)
    m.add_box(82, 168, WALL, 44, 2, 6)

    # Torres M3 traseiras para fixar a tampa
    for px in (4, BASE_W - 10):
        for pz in (4, BASE_H - 10):
            m.add_box(px, BASE_D - 9, pz, 6, 6, 6)

    return m


def construir_frontal():
    m = Malha()
    ox, oy, oz = 3.0, 96.0, BASE_H
    # Flange de base (4 bordas planas apoiando sobre Y=96..166)
    m.add_box(ox, oy, oz, PANEL_W, 8, WALL)
    m.add_box(ox, oy + 62, oz, PANEL_W, 8, WALL)
    m.add_box(ox, oy + 8, oz, 10, 54, WALL)
    m.add_box(ox + PANEL_W - 10, oy + 8, oz, 10, 54, WALL)

    piv = (ox, oy, oz + WALL)
    ang = PANEL_ANG

    # Fundo/base/topo/laterais da caixa inclinada
    m.add_box(ox, oy, oz + WALL, PANEL_W, PANEL_D, WALL, ang, piv)                     # base
    m.add_box(ox, oy, oz + WALL + PANEL_H - WALL, PANEL_W, PANEL_D, WALL, ang, piv)    # topo
    m.add_box(ox, oy, oz + 2 * WALL, WALL, PANEL_D, PANEL_H - 2 * WALL, ang, piv)      # esq
    m.add_box(ox + PANEL_W - WALL, oy, oz + 2 * WALL, WALL, PANEL_D, PANEL_H - 2 * WALL, ang, piv)  # dir

    # Parede frontal ao redor da janela da tela CYD (60x45 mm em X:24..84, Z:+15.5..60.5)
    # Faixa inferior, superior, esquerda, divisoria central e janela fina NFC (1.6 mm)
    m.add_box(ox + WALL, oy, oz + 2 * WALL, 100, WALL, 12.5, ang, piv)                 # abaixo CYD
    m.add_box(ox + WALL, oy, oz + WALL + 60.5, 100, WALL, 12.5, ang, piv)              # acima CYD
    m.add_box(ox + WALL, oy, oz + WALL + 15.5, 21, WALL, 45.0, ang, piv)               # esq CYD
    m.add_box(ox + 84, oy, oz + WALL + 15.5, 19, WALL, 45.0, ang, piv)                 # entre CYD e NFC

    # Area NFC (direita): parede fina de 1.6 mm de PLA (zero metal perto da antena!)
    m.add_box(ox + 103, oy, oz + 2 * WALL, PANEL_W - WALL - 103, 1.6, PANEL_H - 2 * WALL, ang, piv)

    # Guias internas para segurar o modulo PN532 V3
    m.add_box(ox + 105, oy + 1.6, oz + WALL + 13, 45, 7, 2.5, ang, piv)
    m.add_box(ox + 105, oy + 1.6, oz + WALL + 59, 45, 7, 2.5, ang, piv)

    # 4 batentes internos para a placa CYD
    for dx in (11, 91):
        for dz in (12, 56):
            m.add_box(ox + dx, oy + WALL, oz + WALL + dz, 5, 5, 5, ang, piv)

    return m


def construir_braco():
    m = Malha()
    # Flange de fixacao parafusado no lado direito da base (com abertura central p/ cabos)
    fx0, fy0 = ARM_BASE_X - 4, ARM_BASE_Y - 4
    m.add_box(fx0, fy0, BASE_H, ARM_W + 8, 6, 4)
    m.add_box(fx0, fy0 + ARM_D + 2, BASE_H, ARM_W + 8, 6, 4)
    m.add_box(fx0, fy0 + 6, BASE_H, 8, ARM_D - 4, 4)
    m.add_box(fx0 + ARM_W, fy0 + 6, BASE_H, 8, ARM_D - 4, 4)

    # Coluna vertical oca (4 paredes -> canaleta interna para passagem dos fios 5V/GND)
    z0 = BASE_H + 4
    h_col = CAM_H + 12
    m.add_box(ARM_BASE_X, ARM_BASE_Y, z0, ARM_W, 4, h_col)
    m.add_box(ARM_BASE_X, ARM_BASE_Y + ARM_D - 4, z0, ARM_W, 4, h_col)
    m.add_box(ARM_BASE_X, ARM_BASE_Y + 4, z0, 4, ARM_D - 8, h_col)
    m.add_box(ARM_BASE_X + ARM_W - 4, ARM_BASE_Y + 4, z0, 4, ARM_D - 8, h_col)

    # Braco horizontal ate o alojamento da ESP32-S3 (canaleta em U aberto por cima)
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
    # Piso com abertura central 12x12 mm para a lente da camera OV2640
    m.add_box(sx0, sy0, z_arm, S3_W, (S3_D - 12) / 2.0, WALL)
    m.add_box(sx0, QR_CENTER_Y + 6, z_arm, S3_W, (S3_D - 12) / 2.0, WALL)
    m.add_box(sx0, QR_CENTER_Y - 6, z_arm, (S3_W - 12) / 2.0, 12, WALL)
    m.add_box(QR_CENTER_X + 6, QR_CENTER_Y - 6, z_arm, (S3_W - 12) / 2.0, 12, WALL)

    # 4 paredes da caixinha da camera S3
    m.add_box(sx0, sy0, z_arm + WALL, S3_W, WALL, S3_H - WALL)
    m.add_box(sx0, sy0 + S3_D - WALL, z_arm + WALL, S3_W, WALL, S3_H - WALL)
    m.add_box(sx0, sy0 + WALL, z_arm + WALL, WALL, S3_D - 2 * WALL, S3_H - WALL)
    # Parede direita com abertura para passagem dos fios vindos do braco
    m.add_box(sx0 + S3_W - WALL, sy0 + WALL, z_arm + WALL, WALL, 6, S3_H - WALL)
    m.add_box(sx0 + S3_W - WALL, sy0 + S3_D - WALL - 6, z_arm + WALL, WALL, 6, S3_H - WALL)
    return m


def construir_tampa():
    m = Malha()
    # Tampa traseira com recortes para jack P4 5V e chave KCD1
    tx0, ty0, tz0 = WALL + 0.5, BASE_D - WALL, WALL + 0.5
    tw = BASE_W - 2 * WALL - 1.0
    th = BASE_H - 2 * WALL - 1.0

    # Faixas formando recortes P4 (X:20..32) e chave KCD1 (X:46..65.5)
    m.add_box(tx0, ty0, tz0, tw, WALL, 11)                             # faixa inferior
    m.add_box(tx0, ty0, tz0 + 26, tw, WALL, th - 26)                   # faixa superior
    m.add_box(tx0, ty0, tz0 + 11, 16, WALL, 15)                        # esq do P4
    m.add_box(tx0 + 28, ty0, tz0 + 11, 14, WALL, 15)                   # entre P4 e KCD1
    m.add_box(tx0 + 62, ty0, tz0 + 11, tw - 62, WALL, 15)              # direita (ventilacao)
    return m


# ---------------------------------------------------------------------------
# Desenho Tecnico Ortografico em SVG (com cotas reais em mm)
# ---------------------------------------------------------------------------

def gerar_svg():
    os.makedirs(os.path.dirname(PATH_SVG), exist_ok=True)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 780" width="1180" height="780" font-family="Consolas, monospace">
  <rect width="1180" height="780" fill="#0f172a"/>
  <rect x="16" y="16" width="1148" height="748" fill="none" stroke="#334155" stroke-width="2" rx="8"/>

  <!-- Cabecalho -->
  <text x="36" y="48" fill="#60a5fa" font-size="22" font-weight="bold">DEX0199 - PROTOTIPO 3D DE BANCADA (v0.1 TESTE)</text>
  <text x="36" y="70" fill="#94a3b8" font-size="13">Unidades: milimetros (mm) | Tolerancia recomendada de impressao: +0.3 mm | Material: PLA ou PETG | Parede NFC: 1.6 mm</text>

  <!-- ==================== VISTA FRONTAL (Escala 1.75x) ==================== -->
  <g transform="translate(55, 115)">
    <text x="0" y="-12" fill="#f8fafc" font-size="15" font-weight="bold">VISTA FRONTAL (X vs Z)</text>
    <!-- Base (170x46) -> 297.5 x 80.5 px -->
    <rect x="0" y="300" width="297.5" height="80.5" fill="#1e293b" stroke="#60a5fa" stroke-width="2"/>
    <!-- Berco QR batente (96x3) -->
    <rect x="49" y="294.7" width="168" height="5.3" fill="#334155" stroke="#94a3b8" stroke-width="1.5"/>
    <!-- Painel Frontal inclinado (164 x 62 proj) -->
    <rect x="5.2" y="191" width="287" height="109" fill="#172554" stroke="#38bdf8" stroke-width="2" rx="4"/>
    <!-- Janela CYD 2.8" -->
    <rect x="38" y="212" width="105" height="78.7" fill="#0f172a" stroke="#4ade80" stroke-width="2"/>
    <text x="90" y="248" fill="#4ade80" font-size="12" text-anchor="middle">CYD 2.8"</text>
    <text x="90" y="264" fill="#94a3b8" font-size="10" text-anchor="middle">Janela 60x45</text>
    <!-- Area NFC PN532 -->
    <rect x="190" y="214" width="77.8" height="73.5" fill="#0f172a" stroke="#f59e0b" stroke-width="2" stroke-dasharray="5,3"/>
    <text x="229" y="246" fill="#fbbf24" font-size="12" text-anchor="middle">NFC</text>
    <text x="229" y="262" fill="#94a3b8" font-size="10" text-anchor="middle">PN532 (1.6mm)</text>

    <!-- Braco Camera ESP32-S3 (lado direito) -->
    <rect x="248.5" y="28" width="42" height="272" fill="#134e4a" stroke="#2dd4bf" stroke-width="2"/>
    <rect x="93" y="4" width="155.5" height="42" fill="#134e4a" stroke="#2dd4bf" stroke-width="2"/>
    <rect x="93" y="4" width="80.5" height="42" fill="#115e59" stroke="#2dd4bf" stroke-width="2"/>
    <circle cx="133" cy="46" r="6" fill="#f87171"/>
    <text x="133" y="29" fill="#ccfbf1" font-size="11" text-anchor="middle">ESP32-S3</text>
    <line x1="133" y1="52" x2="133" y2="294" stroke="#f87171" stroke-width="1.5" stroke-dasharray="4,4"/>
    <text x="142" y="130" fill="#fca5a5" font-size="11">145 mm</text>
    <text x="142" y="144" fill="#fca5a5" font-size="10">(foco QR)</text>

    <!-- Cotas Frontal -->
    <line x1="0" y1="400" x2="297.5" y2="400" stroke="#94a3b8" stroke-width="1"/>
    <text x="149" y="416" fill="#e2e8f0" font-size="12" text-anchor="middle">170 mm (Largura total)</text>
    <line x1="316" y1="4" x2="316" y2="380.5" stroke="#94a3b8" stroke-width="1"/>
    <text x="324" y="196" fill="#e2e8f0" font-size="12">215 mm</text>
  </g>

  <!-- ==================== VISTA LATERAL DIREITA (Y vs Z) ==================== -->
  <g transform="translate(465, 115)">
    <text x="0" y="-12" fill="#f8fafc" font-size="15" font-weight="bold">VISTA LATERAL (Y vs Z)</text>
    <!-- Base (175x46) -> 306.2 x 80.5 px -->
    <rect x="0" y="300" width="306.2" height="80.5" fill="#1e293b" stroke="#60a5fa" stroke-width="2"/>
    <!-- Berco QR -->
    <rect x="5.2" y="294.7" width="168" height="5.3" fill="#334155" stroke="#94a3b8" stroke-width="1.5"/>
    <text x="89" y="287" fill="#cbd5e1" font-size="11" text-anchor="middle">Berco QR (90x90 mm)</text>

    <!-- Painel Inclinado 35° (em Y=96..170) -->
    <polygon points="168,300 213,300 289,192 244,192" fill="#172554" stroke="#38bdf8" stroke-width="2"/>
    <text x="230" y="250" fill="#7dd3fc" font-size="11" text-anchor="middle">35°</text>

    <!-- Mastro + Alojamento S3 -->
    <rect x="59.5" y="4" width="49" height="296" fill="#134e4a" stroke="#2dd4bf" stroke-width="2" fill-opacity="0.65"/>
    <rect x="56" y="4" width="56" height="42" fill="#115e59" stroke="#2dd4bf" stroke-width="2"/>
    <text x="84" y="29" fill="#ccfbf1" font-size="11" text-anchor="middle">S3 CAM</text>

    <!-- Cotas Lateral -->
    <line x1="0" y1="400" x2="306.2" y2="400" stroke="#94a3b8" stroke-width="1"/>
    <text x="153" y="416" fill="#e2e8f0" font-size="12" text-anchor="middle">175 mm (Profundidade)</text>
    <line x1="-18" y1="300" x2="-18" y2="380.5" stroke="#94a3b8" stroke-width="1"/>
    <text x="-24" y="344" fill="#e2e8f0" font-size="11" text-anchor="end">46</text>
  </g>

  <!-- ==================== PLANTA INTERNA DA BASE (X vs Y) ==================== -->
  <g transform="translate(835, 115)">
    <text x="0" y="-12" fill="#f8fafc" font-size="15" font-weight="bold">PLANTA DA BASE (X vs Y)</text>
    <!-- Base (170x175) -> 297.5 x 306.2 px -->
    <rect x="0" y="0" width="297.5" height="306.2" fill="#1e293b" stroke="#60a5fa" stroke-width="2"/>
    <!-- Berco QR (frente superior) -->
    <rect x="54.2" y="5.2" width="157.5" height="157.5" fill="#0f172a" stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="6,3"/>
    <text x="133" y="78" fill="#cbd5e1" font-size="12" text-anchor="middle">Berco QR Fosco</text>
    <text x="133" y="95" fill="#94a3b8" font-size="10" text-anchor="middle">90 x 90 mm (teto Z=46)</text>

    <!-- Base do Mastro S3 -->
    <rect x="248.5" y="59.5" width="42" height="49" fill="#134e4a" stroke="#2dd4bf" stroke-width="2"/>
    <text x="269" y="87" fill="#ccfbf1" font-size="10" text-anchor="middle">Mastro</text>

    <!-- Divisoria interna -->
    <line x1="6" y1="170" x2="291" y2="170" stroke="#475569" stroke-width="1.5" stroke-dasharray="4,4"/>

    <!-- Baia 4x Pilhas AA -->
    <rect x="14" y="178" width="115.5" height="105" fill="#422006" stroke="#f59e0b" stroke-width="2"/>
    <text x="72" y="226" fill="#fbbf24" font-size="12" text-anchor="middle">4x Pilhas AA</text>
    <text x="72" y="242" fill="#fcd34d" font-size="10" text-anchor="middle">66 x 60 x 18 mm</text>

    <!-- Baia Power Failover -->
    <rect x="147" y="184" width="77" height="59.5" fill="#3b0764" stroke="#c084fc" stroke-width="2"/>
    <text x="185" y="210" fill="#e9d5ff" font-size="10" text-anchor="middle">Buck 4.5V</text>
    <text x="185" y="224" fill="#d8b4fe" font-size="9" text-anchor="middle">+ 2x SS34 + Cap</text>

    <!-- Baia RTC DS3231 -->
    <rect x="143.5" y="252" width="70" height="42" fill="#064e3b" stroke="#34d399" stroke-width="2"/>
    <text x="178" y="276" fill="#6ee7b7" font-size="10" text-anchor="middle">RTC DS3231</text>

    <!-- Tampa traseira: Jack P4 + Chave -->
    <rect x="35" y="298" width="21" height="8" fill="#ef4444"/>
    <text x="45" y="322" fill="#fca5a5" font-size="10" text-anchor="middle">5V</text>
    <rect x="80" y="298" width="34" height="8" fill="#f97316"/>
    <text x="97" y="322" fill="#fdba74" font-size="10" text-anchor="middle">Chave</text>
  </g>

  <!-- ==================== TABELA DE MEDIDAS E NOTAS ==================== -->
  <g transform="translate(36, 565)">
    <rect x="0" y="0" width="1108" height="176" fill="#1e293b" stroke="#334155" stroke-width="1.5" rx="6"/>
    <text x="18" y="26" fill="#60a5fa" font-size="14" font-weight="bold">MEDIDAS PREVISTAS POR COMPONENTE (PROTOTIPO DE TESTE v0.1 - CONFERIR COM PAQUIMETRO)</text>

    <text x="18" y="52" fill="#e2e8f0" font-size="12">1. 01_base_e_berco_qr.stl      : 170.0 x 175.0 x 49.0 mm  | Berco QR 90x90 mm + baias internas (4xAA, Buck/Diodos, DS3231)</text>
    <text x="18" y="74" fill="#e2e8f0" font-size="12">2. 02_painel_frontal_cyd_nfc.stl: 164.0 x 70.0 x 77.2 mm   | Inclinacao 35° p/ usuario, janela CYD 60x45 mm, parede NFC 1.6 mm</text>
    <text x="18" y="96" fill="#e2e8f0" font-size="12">3. 03_braco_camera_s3.stl      : 117.0 x 36.0 x 169.0 mm  | Lente ESP32-S3 a 145 mm acima do berco QR, canaleta interna</text>
    <text x="18" y="118" fill="#e2e8f0" font-size="12">4. 04_tampa_traseira.stl       : 163.0 x 3.0 x 39.0 mm    | Acesso p/ pilhas e CR2032, furo P4/USB-C 5V + recorte KCD1 19.5x13 mm</text>
    <text x="18" y="146" fill="#fbbf24" font-size="12">Fixacao: 12x parafusos M3x10mm (4x CYD, 4x painel na base, 4x braco na base) + 4x M3x8mm (tampa traseira) | Impressao 20% infill, 0.20mm</text>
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
