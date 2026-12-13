#!/usr/bin/env python3
"""Parametros mestres (v2.0) do Totem de Bancada DEX0199.

Unica fonte de verdade (mm) compartilhada por:
  - hardware/3d/gerar_stl.py
  - hardware/3d/validar_3d.py
  - hardware/3d/totem_dex0199.scad (espelho 1:1)
  - docs/hardware/img/desenho_tecnico_3d.svg
"""

import math

# ===========================================================================
# 1. DIMENSOES GERAIS & MESA FDM (<= 180 x 180 mm, Bambu A1 Mini / Ender 3)
# ===========================================================================
FDM_BED_MAX = 180.0
WALL = 3.0
COVER_T = 3.0
M3_CLEAR_D = 3.4       # Furo passante M3 (folga FDM)
M3_TAP_D = 2.9         # Furo autorroscante / piloto M3 (CYD)
M3_NUT_AF = 5.6        # Porca sextavada M3 entre faces (5.5 + 0.1 folga)
M3_NUT_H = 2.8         # Altura da porca M3 (2.4 + 0.4 folga)

# ===========================================================================
# 2. PECA 01 (BASE + BERCO QR) & PECA 05 (TAMPA INFERIOR)
# ===========================================================================
BASE_W = 160.0         # X: 0 .. 160
BASE_D = 166.0         # Y: 0 .. 166
BASE_H = 28.0          # Z total montado (tampa 0..3 + base 3..28)
BASE_Z0 = COVER_T      # 3.0 mm (base apoia sobre a tampa inferior)
BASE_TOP_T = 3.0       # Teto da base: Z = 25.0 .. 28.0
BASE_CAVITY_H = BASE_H - COVER_T - BASE_TOP_T  # 22.0 mm livres internos

# Orelhas laterais de ancoragem na bancada (Peca 05) -> 160 + 2*8.5 = 177 mm <= 180
EAR_PROTRUDE = 8.5
EAR_Y0 = 74.0
EAR_Y1 = 92.0
EAR_HOLE_D = 4.5
EAR_HOLES = [(-4.2, 83.0), (BASE_W + 4.2, 83.0)]

# Pes antiderrapantes de silicone/borracha (rebaixos na face inferior Z = 0..1.5)
FOOT_DIA = 12.0
FOOT_DEPTH = 1.5
FEET_XY = [
    (16.0, 16.0),
    (BASE_W - 16.0, 16.0),
    (16.0, BASE_D - 16.0),
    (BASE_W - 16.0, BASE_D - 16.0),
]

# Berco QR aberto na frente (-Y), esquerda (-X) e direita (+X)
# Guias em L rebaixadas 0.8 mm no teto Z=28 (imprime 100% plano de cabeca p/ baixo!)
QR_CX = 58.0
QR_CY = 33.0
QR_TARGET = 58.0
QR_GROOVE_D = 0.8
QR_GROOVE_W = 2.0

# Baia de lastro (frente, sob berco QR) e baia de energia 5V / Mini-UPS (tras)
BALLAST_BAY = (14.0, 146.0, 8.0, 62.0, BASE_Z0, BASE_H - BASE_TOP_T)   # 132x54x22
POWER_BAY = (50.0, 152.0, 74.0, 152.0, BASE_Z0, BASE_H - BASE_TOP_T)   # 102x78x22

# Recorte traseiro cabo USB-C 5V + labirinto prensa-cabo em S
PWR_CABLE_X0 = 104.0
PWR_CABLE_X1 = 116.0
PWR_CABLE_Z0 = BASE_Z0
PWR_CABLE_Z1 = 11.0

# Furos M3: Base <-> Tampa Inferior (4x M3x10, sem colidir com mastro ou painel)
BASE_COVER_HOLES = [
    (8.0, 8.0),
    (BASE_W - 8.0, 8.0),
    (48.0, BASE_D - 8.0),
    (BASE_W - 8.0, BASE_D - 8.0),
]

# Furos M3: Base <-> Painel Frontal (4x M3x10, livres de CYD/DS3231 e >= 24 mm da PN532)
PANEL_MOUNT_HOLES = [
    (10.0, 94.0),
    (94.0, 85.0),
    (10.0, 114.0),
    (140.0, 113.0),
]

# Passagem de cabos Base <-> Painel Frontal (sob conectores P1/P3/CN1 da CYD)
PANEL_CABLE_X0 = 20.0
PANEL_CABLE_X1 = 40.0
PANEL_CABLE_Y0 = 96.0
PANEL_CABLE_Y1 = 112.0

# ===========================================================================
# 3. PECA 02 (PAINEL FRONTAL 35 deg) & PECA 06 (TAMPA TRASEIRA DO PAINEL)
# ===========================================================================
PANEL_ANG_DEG = 35.0
PANEL_ANG_RAD = math.radians(PANEL_ANG_DEG)
PANEL_SIN = math.sin(PANEL_ANG_RAD)
PANEL_COS = math.cos(PANEL_ANG_RAD)
PANEL_TAN = math.tan(PANEL_ANG_RAD)

PANEL_X0 = 0.0
PANEL_X1 = BASE_W              # 160.0
PANEL_Y0 = 66.0                # Aresta frontal inferior (sobre Z = 28.000)
PANEL_Y1 = 120.0               # Face traseira do corpo (54.0 mm profundidade)
PANEL_LID_Y1 = PANEL_Y1 + COVER_T  # 123.0 mm (1.0 mm folga ate pedestal Y=124!)
PANEL_Z0 = BASE_H              # 28.000 mm EXATO (ZERO afundamento em Z!)
PANEL_Z1 = 84.0                # 56.0 mm altura vertical -> 68.363 mm rampa
PANEL_SLANT_H = (PANEL_Z1 - PANEL_Z0) / PANEL_COS  # 68.3634 mm
PANEL_TOP_Y0 = PANEL_Y0 + (PANEL_Z1 - PANEL_Z0) * PANEL_TAN  # 105.2116 mm

# Coordenadas locais (u, v, w) sobre a face frontal inclinada (w=0 face externa lisa)
# u = X, v = distancia subindo pela rampa, w = profundidade perpendicular p/ dentro
def panel_uvw_to_xyz(u, v, w):
    y = PANEL_Y0 + v * PANEL_SIN + w * PANEL_COS
    z = PANEL_Z0 + v * PANEL_COS - w * PANEL_SIN
    return (u, y, z)

# ESP32-2432S028R (CYD 2.8"): PCB 86.0 x 50.0 mm, furacao real 78.0 x 42.0 mm
CYD_PCB_W = 86.0
CYD_PCB_H = 50.0
CYD_HOLE_DX = 78.0
CYD_HOLE_DY = 42.0
CYD_U_CENTER = 46.4            # PCB X: 3.4 .. 89.4 (0.4 mm da parede esq p/ USB)
CYD_V_CENTER = 35.5            # PCB v: 10.5 .. 60.5
CYD_TFT_W = 57.6               # Area ativa real do TFT
CYD_TFT_H = 43.2
CYD_WIN_W = 58.5               # Janela frontal com folga
CYD_WIN_H = 44.0
CYD_TFT_OFFSET_U = 5.3         # Deslocamento assimetrico real (+5.3 mm: 19.5 esq / 8.9 dir)
CYD_WIN_U0 = CYD_U_CENTER + CYD_TFT_OFFSET_U - CYD_WIN_W / 2.0  # 22.45
CYD_WIN_U1 = CYD_U_CENTER + CYD_TFT_OFFSET_U + CYD_WIN_W / 2.0  # 80.95
CYD_WIN_V0 = CYD_V_CENTER - CYD_WIN_H / 2.0                     # 13.50
CYD_WIN_V1 = CYD_V_CENTER + CYD_WIN_H / 2.0                     # 57.50
CYD_STANDOFF_H = 4.5           # w: 3.0 .. 7.5 (alivio total da borda do touch)
CYD_STANDOFF_W = 6.2
CYD_HOLES_UV = [
    (CYD_U_CENTER - CYD_HOLE_DX / 2.0, CYD_V_CENTER - CYD_HOLE_DY / 2.0),  # (7.4, 14.5)
    (CYD_U_CENTER + CYD_HOLE_DX / 2.0, CYD_V_CENTER - CYD_HOLE_DY / 2.0),  # (85.4, 14.5)
    (CYD_U_CENTER - CYD_HOLE_DX / 2.0, CYD_V_CENTER + CYD_HOLE_DY / 2.0),  # (7.4, 56.5)
    (CYD_U_CENTER + CYD_HOLE_DX / 2.0, CYD_V_CENTER + CYD_HOLE_DY / 2.0),  # (85.4, 56.5)
]

# Janelas laterais esquerdas CYD (Micro-USB + RST/BOOT e microSD; ponte 16mm sem suporte)
CYD_SIDE_SLOTS_VW = [
    (18.0, 34.0, 6.0, 17.5),   # microSD + P1
    (38.0, 54.0, 6.0, 17.5),   # Micro-USB + RST/BOOT
]

# PN532 V3 Red (42.7 x 40.4 mm, alojamento 43.4 x 41.2 mm)
# Keep-out real entre borda direita da CYD (89.4) e PN532 PCB (111.95) = 22.55 mm >= 22 mm!
NFC_PCB_W = 42.7
NFC_PCB_H = 40.4
NFC_POCKET_W = 43.4
NFC_POCKET_H = 41.2
NFC_WALL_T = 1.2               # Parede frontal LISA e continua de 1.2 mm (sem degrau externo!)
NFC_U0 = 111.6                 # Pocket u: 111.6 .. 155.0
NFC_U1 = NFC_U0 + NFC_POCKET_W # 155.0
NFC_V0 = 14.9                  # Pocket v: 14.9 .. 56.1
NFC_V1 = NFC_V0 + NFC_POCKET_H # 56.1
NFC_U_CENTER = (NFC_U0 + NFC_U1) / 2.0  # 133.3
NFC_V_CENTER = (NFC_V0 + NFC_V1) / 2.0  # 35.5
NFC_RAIL_H = 7.2               # Guias plasticas internas (w: 1.2 .. 7.2, zero metal!)

# DS3231 ZS-042 (38.0 x 22.0 x 14.0 mm, alojamento 39.0 x 23.0 x 15.0 mm)
# Montado vertical dentro do painel (CR2032 virada p/ tampa traseira +Y, I2C < 5 cm!)
RTC_PCB_W = 38.0
RTC_PCB_H = 22.0
RTC_PCB_D = 14.0
RTC_X0 = 50.5                  # X: 50.5 .. 89.5 (39.0 mm; >= 22.4 mm da PN532!)
RTC_X1 = 89.5
RTC_Y0 = 104.0                 # Y: 104.0 .. 119.0 (15.0 mm p/ modulo 14 mm)
RTC_Y1 = 119.0
RTC_Z0 = PANEL_Z0 + WALL       # 31.0
RTC_Z1 = RTC_Z0 + 21.0         # 52.0 (21.0 mm paredes do berco; 1.5 mm folga ate speaker Z=53.5!)

# Tampa Traseira do Painel (Peca 06): 4 parafusos TODOS fora da sombra do mastro (X>42)!
PANEL_LID_HOLES_XZ = [
    (45.5, 34.5),
    (45.5, 77.5),
    (153.5, 34.5),
    (153.5, 77.5),
]

# Mini Alto-Falante 8 ohm (O24 mm, GPIO 26 CYD) na tampa traseira (31.95 mm da PN532!)
SPK_DIA = 24.0
SPK_CX = 68.0
SPK_CZ = 67.0
SPK_BOX_HALF = 13.5            # Z: 53.5..80.5 -> folga p/ DS3231 (Z<=52) e teto interno (Z=81)!

# Dedos retentores internos do PN532 na tampa traseira (Y=91..120, zero metal!)
NFC_RETAINERS_XZ = [
    (122.0, 126.0, 52.0, 58.0),
    (141.0, 145.0, 52.0, 58.0),
]
NFC_RETAINER_Y0 = 92.0

# ===========================================================================
# 4. PECA 04 (PEDESTAL MASTRO) & PECA 03 (BRACO CAMERA S3) & PECA 07 (TAMPA S3)
# ===========================================================================
# Posicao: Traseira-Esquerda (X: 0..42, Y: 124..166) -> 100% frente e NFC livres!
MAST_X0 = 0.0
MAST_X1 = 42.0
MAST_Y0 = 124.0                # 1.0 mm livre atras da tampa do painel (Y=123.0)
MAST_Y1 = BASE_D               # 166.0
MAST_CX = 21.0
MAST_CY = 145.0

# 4 furos M3 EXTERNOS a coluna (28 x 32 mm, acessiveis por cima com chave!)
MAST_MOUNT_HOLES = [
    (7.0,  129.0),
    (35.0, 129.0),
    (7.0,  161.0),
    (35.0, 161.0),
]

# Passa-cabo vertical Base -> Pedestal -> Mastro (16x16 mm >= O16 mm)
MAST_CABLE_X0 = 13.0
MAST_CABLE_X1 = 29.0
MAST_CABLE_Y0 = 137.0
MAST_CABLE_Y1 = 153.0

# Pedestal intermediario (Peca 04): eleva o flange para Z=60 -> braco fica com 170 mm <= 176 mm!
PEDESTAL_Z0 = BASE_H           # 28.0
PEDESTAL_Z1 = 60.0             # 32.0 mm de altura

# Braco Camera S3 (Peca 03): imprime DEITADO em X=0 (161 x 170 x 94 mm -> cabe em 180x180!)
ARM_Z0 = PEDESTAL_Z1           # 60.0
ARM_FLANGE_H = 5.0             # Z: 60 .. 65
COL_X0 = 0.0
COL_X1 = 22.0                  # 22 x 22 mm (encaixe flush com S3_X0=22.0, mais leve e rigido!)
COL_Y0 = 134.0
COL_Y1 = 156.0                 # furos em Y=129, 161 e X=35 ficam 100% externos!
ARM_BEAM_Z1 = 222.0            # Braco horizontal 22x22 mm (Z: 200..222) -> economiza ~40g PLA!

# Canaleta de cabeamento traseira/interna continua 10 x 10 mm (aberta em +X -> 0 suportes!)
CH_X0 = 12.0
CH_X1 = 22.0
CH_Y0 = 140.0
CH_Y1 = 150.0

# Optica OV2640: d = 175.000 mm EXATOS acima do Berco QR (Z = 28.0)!
OPTICAL_DIST_D = 175.0
Z_LENS_PLANE = BASE_H + OPTICAL_DIST_D  # 203.000 mm
S3_FLOOR_T = 4.0               # Z: 200.0 .. 204.0 (cone 45 deg O10 -> O18 mm!)
S3_Z0 = 200.0                  # Face inferior do cabecote S3
S3_CAV_Z0 = S3_Z0 + S3_FLOOR_T # 204.0
S3_CAV_H = 26.0                # Cavidade interna 26.0 mm (Z: 204 .. 230)
S3_Z1 = S3_CAV_Z0 + S3_CAV_H   # 230.0 (altura total braco = 230 - 60 = 170.0 mm <= 176!)

# Cavidade interna generosa ESP32-S3-CAM: 66.0 x 38.0 x 26.0 mm centrada em (QR_CX, QR_CY)
S3_CAV_W = 66.0                # X: 25.0 .. 91.0
S3_CAV_D = 38.0                # Y: 14.0 .. 52.0
S3_X0 = QR_CX - S3_CAV_W / 2.0 - WALL  # 22.0
S3_X1 = QR_CX + S3_CAV_W / 2.0 + WALL  # 94.0 (72.0 mm externo)
S3_Y0 = QR_CY - S3_CAV_D / 2.0 - WALL  # 11.0
S3_Y1 = QR_CY + S3_CAV_D / 2.0 + WALL  # 55.0 (44.0 mm externo)
S3_CAV_X0 = S3_X0 + WALL       # 25.0
S3_CAV_X1 = S3_X1 - WALL       # 91.0
S3_CAV_Y0 = S3_Y0 + WALL       # 14.0
S3_CAV_Y1 = S3_Y1 - WALL       # 52.0

# Colar optico interno OV2640 (8.4 x 8.4 mm) + abertura conica O10 -> O18 mm
COLLAR_INNER = 8.4
COLLAR_WALL = 2.4
COLLAR_SEAT_D = 8.0            # Degrau de apoio (Z: 204..205) p/ sensor 8x8 nao cair
COLLAR_Z0 = S3_CAV_Z0          # 204.0
COLLAR_SEAT_Z1 = 205.0         # Prateleira 1.0 mm
COLLAR_Z1 = 209.5              # Altura do colar 4.5 mm
CONE_TOP_D = 10.0              # Z = 204.0
CONE_BOT_D = 18.0              # Z = 200.0 (45 deg anti-vinhetamento!)

# 2 furos LED brancos difusos 5 mm a 45 deg (iluminacao obliqua anti-glare)
LED_HOLE_D = 5.4
LED_OFFSET_X = 20.0            # Topo em X = QR_CX +/- 20 -> fundo em QR_CX +/- 16 (45 deg!)
LED_SHIFT_45 = S3_FLOOR_T      # 4.0 mm em X para 4.0 mm em Z = 45.0 deg exatos!

# Janela lateral USB-C + botao BOOT na face direita (+X = 91..94)
S3_USB_Y0 = QR_CY - 11.0       # 22.0 .. 44.0 (22.0 mm)
S3_USB_Y1 = QR_CY + 11.0
S3_USB_Z0 = S3_CAV_Z0 + 3.0    # 207.0 .. 230.0 (aberto ate o topo da tampa 07)

# Abas externas da tampa S3 (Peca 07: 4x M3 fora da cavidade 66x38!)
S3_TAB_Y0 = S3_Y0 - 6.0        # 5.0
S3_TAB_Y1 = S3_Y1 + 6.0        # 61.0
S3_LID_Z0 = S3_Z1              # 230.0
S3_LID_Z1 = S3_Z1 + COVER_T    # 233.0
S3_LID_HOLES_XY = [
    (34.0, S3_Y0 - 3.0),       # (34.0, 8.0) - simetrico ao redor de QR_CX=58!
    (82.0, S3_Y0 - 3.0),       # (82.0, 8.0)
    (34.0, S3_Y1 + 3.0),       # (34.0, 58.0)
    (82.0, S3_Y1 + 3.0),       # (82.0, 58.0)
]

# Venezianas termicas (< 2.0 mm a prova de dedo - CAD-19)
VENT_SLOT_W = 1.8

# ===========================================================================
# 5. OPTICA OV2640 (VGA 640x480) & ESTATICA (LASTRO + PES DE SILICONE)
# ===========================================================================
OV2640_SENSOR_W = 3.52         # mm (1600 x 2.2 um)
OV2640_SENSOR_H = 2.64         # mm (1200 x 2.2 um)
OV2640_FOCAL_MM = 3.4          # Lente padrao 66 deg DFOV (f ~ 3.4 mm)
OV2640_FNUMBER = 2.2
VGA_W = 640
VGA_H = 480
QR_MODULES_V1 = 21             # QR Versao 1 (21x21, ex.: DEX-0001)

BALLAST_MASS_G = 500.0         # Lastro barato (arruelas/barra aco) na baia frontal
SILICONE_MU = 0.85             # Coeficiente de atrito pes de silicone em bancada
PLA_DENSITY_G_CM3 = 1.24       # Densidade solida do PLA
FDM_EFFECTIVE_FILL = 0.45      # Fracao efetiva (3 perimetros + 20% infill)
