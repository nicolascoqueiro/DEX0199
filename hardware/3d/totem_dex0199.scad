// ============================================================================
// DEX0199 - Gabinete Totem de Bancada (v2.0 - VALIDADO MANIFOLD & 0% SUPORTES)
// 100% sincronizado 1:1 com hardware/3d/dimensoes_v2.py e gerar_stl.py!
// Todas as medidas estao em milimetros (mm).
//
// Pecas disponiveis para visualizacao / exportacao no OpenSCAD:
//   "montado"      -> visao geral montada (ZERO colisoes entre pecas)
//   "base"         -> Peca 01: Base + Berco QR aberto + baias + prensa-cabo S
//   "frontal"      -> Peca 02: Painel 35 deg (base plana Z=28, CYD+PN532+DS3231)
//   "braco"        -> Peca 03: Braco Camera ESP32-S3 (d=175mm, cone 45 deg, LEDs)
//   "pedestal"     -> Peca 04: Pedestal Mastro traseiro-esquerdo (porcas M3)
//   "tampa_inf"    -> Peca 05: Tampa Inferior + pes silicone + orelhas bancada
//   "tampa_painel" -> Peca 06: Tampa Traseira Painel + retentor NFC + speaker
//   "tampa_s3"     -> Peca 07: Tampa Superior S3 + venezianas termicas (<2 mm)
// ============================================================================

part = "montado"; // [montado, base, frontal, braco, pedestal, tampa_inf, tampa_painel, tampa_s3]
$fn = 32;

// ============================================================================
// 1. PARAMETROS MESTRES (ESPELHO EXATO 1:1 DE dimensoes_v2.py)
// ============================================================================
WALL         = 3.0;
COVER_T      = 3.0;
M3_CLEAR_D   = 3.4;
M3_TAP_D     = 2.9;
M3_NUT_AF    = 5.6;
M3_NUT_H     = 2.8;

// Base & Tampa Inferior (cabe em mesa 180x180 mm!)
BASE_W       = 160.0;
BASE_D       = 166.0;
BASE_H       = 28.0;
BASE_Z0      = COVER_T;          // 3.0
BASE_TOP_T   = 3.0;              // Z = 25.0 .. 28.0

EAR_PROTRUDE = 8.5;              // Total X com orelhas = 177.0 mm <= 180 mm
EAR_Y0       = 74.0;
EAR_Y1       = 92.0;
EAR_HOLE_D   = 4.5;
EAR_HOLES    = [[-4.2, 83.0], [BASE_W + 4.2, 83.0]];

FOOT_DIA     = 12.0;
FOOT_DEPTH   = 1.5;
FEET_XY      = [[16.0, 16.0], [BASE_W - 16.0, 16.0], [16.0, BASE_D - 16.0], [BASE_W - 16.0, BASE_D - 16.0]];

// Berco QR aberto (marcas L rebaixadas 0.8 mm em Z=28 -> imprime invertido sem suportes!)
QR_CX        = 58.0;
QR_CY        = 33.0;
QR_TARGET    = 58.0;
QR_GROOVE_D  = 0.8;
QR_GROOVE_W  = 2.0;

// Recorte traseiro 5V USB-C + prensa-cabo S
PWR_CABLE_X0 = 104.0;
PWR_CABLE_X1 = 116.0;
PWR_CABLE_Z0 = BASE_Z0;
PWR_CABLE_Z1 = 11.0;

// Furacoes M3 compartilhadas (alinhamento 0.000 mm entre pecas)
BASE_COVER_HOLES  = [[8.0, 8.0], [BASE_W - 8.0, 8.0], [48.0, BASE_D - 8.0], [BASE_W - 8.0, BASE_D - 8.0]];
PANEL_MOUNT_HOLES = [[10.0, 94.0], [94.0, 85.0], [10.0, 114.0], [140.0, 113.0]];
MAST_MOUNT_HOLES  = [[7.0, 129.0], [35.0, 129.0], [7.0, 161.0], [35.0, 161.0]];

// Passagens de cabeamento
PANEL_CABLE_X0 = 20.0;  PANEL_CABLE_X1 = 40.0;
PANEL_CABLE_Y0 = 96.0;  PANEL_CABLE_Y1 = 112.0;
MAST_CABLE_X0  = 13.0;  MAST_CABLE_X1  = 29.0;
MAST_CABLE_Y0  = 137.0; MAST_CABLE_Y1  = 153.0;

// Painel Frontal 35 deg (cunha fechada com base 100% plana em Z = 28.000 mm!)
PANEL_ANG_DEG = 35.0;
PANEL_SIN     = sin(PANEL_ANG_DEG);
PANEL_COS     = cos(PANEL_ANG_DEG);
PANEL_TAN     = tan(PANEL_ANG_DEG);
PANEL_X0      = 0.0;
PANEL_X1      = BASE_W;
PANEL_Y0      = 66.0;
PANEL_Y1      = 120.0;
PANEL_LID_Y1  = PANEL_Y1 + COVER_T;  // 123.0 (1.0 mm folga ate pedestal Y=124)
PANEL_Z0      = BASE_H;              // 28.000 EXATO
PANEL_Z1      = 84.0;
PANEL_SLANT_H = (PANEL_Z1 - PANEL_Z0) / PANEL_COS;
PANEL_TOP_Y0  = PANEL_Y0 + (PANEL_Z1 - PANEL_Z0) * PANEL_TAN;

// ESP32-2432S028R (CYD): PCB 86x50, furos 78x42, TFT 57.6x43.2 com offset +5.3 mm!
CYD_HOLE_DX      = 78.0;
CYD_HOLE_DY      = 42.0;
CYD_U_CENTER     = 46.4;
CYD_V_CENTER     = 35.5;
CYD_WIN_W        = 58.5;
CYD_WIN_H        = 44.0;
CYD_TFT_OFFSET_U = 5.3;
CYD_WIN_U0       = CYD_U_CENTER + CYD_TFT_OFFSET_U - CYD_WIN_W / 2;
CYD_WIN_V0       = CYD_V_CENTER - CYD_WIN_H / 2;
CYD_STANDOFF_H   = 4.5;
CYD_STANDOFF_W   = 6.2;
CYD_HOLES_UV     = [
    [CYD_U_CENTER - CYD_HOLE_DX/2, CYD_V_CENTER - CYD_HOLE_DY/2],
    [CYD_U_CENTER + CYD_HOLE_DX/2, CYD_V_CENTER - CYD_HOLE_DY/2],
    [CYD_U_CENTER - CYD_HOLE_DX/2, CYD_V_CENTER + CYD_HOLE_DY/2],
    [CYD_U_CENTER + CYD_HOLE_DX/2, CYD_V_CENTER + CYD_HOLE_DY/2],
];
CYD_SIDE_SLOTS_VW = [[18.0, 34.0, 6.0, 17.5], [38.0, 54.0, 6.0, 17.5]];

// PN532 V3 Red (keep-out >= 22.5 mm da CYD, parede frontal lisa de 1.2 mm!)
NFC_POCKET_W = 43.4;
NFC_POCKET_H = 41.2;
NFC_WALL_T   = 1.2;
NFC_U0       = 111.6;
NFC_V0       = 14.9;
NFC_RAIL_H   = 7.2;

// DS3231 ZS-042 interno no painel (I2C < 5 cm, CR2032 acessivel pela tampa traseira!)
RTC_X0 = 50.5;  RTC_X1 = 89.5;
RTC_Y0 = 104.0; RTC_Y1 = 119.0;
RTC_Z0 = PANEL_Z0 + WALL; // 31.0
RTC_Z1 = 52.0;

// Tampa Traseira do Painel + Speaker O24 mm (GPIO 26)
PANEL_LID_HOLES_XZ = [[45.5, 34.5], [45.5, 77.5], [153.5, 34.5], [153.5, 77.5]];
SPK_DIA      = 24.0;
SPK_CX       = 68.0;
SPK_CZ       = 67.0;
SPK_BOX_HALF = 13.5;
NFC_RETAINERS_XZ = [[122.0, 126.0, 52.0, 58.0], [141.0, 145.0, 52.0, 58.0]];
NFC_RETAINER_Y0  = 92.0;

// Pedestal & Braco Camera ESP32-S3 (Mastro Traseiro-Esquerdo, d = 175.000 mm!)
MAST_X0      = 0.0;   MAST_X1 = 42.0;
MAST_Y0      = 124.0; MAST_Y1 = BASE_D;
MAST_CX      = 21.0;  MAST_CY = 145.0;
PEDESTAL_Z0  = BASE_H;  // 28.0
PEDESTAL_Z1  = 60.0;
ARM_Z0       = PEDESTAL_Z1;
ARM_FLANGE_H = 5.0;
COL_X0       = 0.0;   COL_X1 = 22.0;
COL_Y0       = 134.0; COL_Y1 = 156.0;
ARM_BEAM_Z1  = 222.0;
CH_X0        = 12.0;  CH_X1  = 22.0;
CH_Y0        = 140.0; CH_Y1  = 150.0;

OPTICAL_DIST_D = 175.0;
S3_FLOOR_T     = 4.0;
S3_Z0          = 200.0;
S3_CAV_Z0      = S3_Z0 + S3_FLOOR_T;  // 204.0 (lente em Z=203.0 -> d=175.0 mm!)
S3_CAV_H       = 26.0;
S3_Z1          = S3_CAV_Z0 + S3_CAV_H; // 230.0 (altura braco = 170 mm <= 176!)
S3_CAV_W       = 66.0;
S3_CAV_D       = 38.0;
S3_X0          = QR_CX - S3_CAV_W/2 - WALL; // 22.0
S3_X1          = QR_CX + S3_CAV_W/2 + WALL; // 94.0
S3_Y0          = QR_CY - S3_CAV_D/2 - WALL; // 11.0
S3_Y1          = QR_CY + S3_CAV_D/2 + WALL; // 55.0
S3_CAV_X0      = S3_X0 + WALL;
S3_CAV_X1      = S3_X1 - WALL;
S3_CAV_Y0      = S3_Y0 + WALL;
S3_CAV_Y1      = S3_Y1 - WALL;

COLLAR_INNER   = 8.4;
COLLAR_WALL    = 2.4;
COLLAR_SEAT_D  = 8.0;
COLLAR_SEAT_Z1 = 205.0;
COLLAR_Z1      = 209.5;
CONE_TOP_D     = 10.0;
CONE_BOT_D     = 18.0;
LED_HOLE_D     = 5.4;
LED_OFFSET_X   = 20.0;
S3_USB_Y0      = QR_CY - 11.0;
S3_USB_Y1      = QR_CY + 11.0;
S3_USB_Z0      = S3_CAV_Z0 + 3.0;
S3_TAB_Y0      = S3_Y0 - 6.0;
S3_TAB_Y1      = S3_Y1 + 6.0;
S3_LID_Z0      = S3_Z1;
S3_LID_Z1      = S3_Z1 + COVER_T;
S3_LID_HOLES_XY = [[34.0, S3_Y0 - 3.0], [82.0, S3_Y0 - 3.0], [34.0, S3_Y1 + 3.0], [82.0, S3_Y1 + 3.0]];
VENT_SLOT_W    = 1.8;

// ============================================================================
// PECA 01: BASE + BERCO QR ABERTO
// ============================================================================
module peca_base() {
    z0 = BASE_Z0;
    z1 = BASE_H;
    z_in = BASE_H - BASE_TOP_T;
    difference() {
        union() {
            // Casco principal aberto por baixo
            difference() {
                translate([0, 0, z0]) cube([BASE_W, BASE_D, z1 - z0]);
                translate([WALL, WALL, z0 - 0.5])
                    cube([BASE_W - 2*WALL, BASE_D - 2*WALL, z_in - z0 + 0.5]);
            }
            // 4 torres internas p/ tampa inferior (com rasgo de porca M3 cativa)
            for (h = BASE_COVER_HOLES) {
                bx = h[0]; by = h[1];
                x0 = max(WALL, bx - 5.0); x1 = min(BASE_W - WALL, bx + 5.0);
                y0 = max(WALL, by - 5.0); y1 = min(BASE_D - WALL, by + 5.0);
                translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z_in - z0]);
            }
            // Divisoria interna rasa entre lastro (frente) e energia 5V (tras)
            difference() {
                translate([WALL, 65.0, 17.0]) cube([BASE_W - 2*WALL, 2.5, z_in - 17.0]);
                translate([16.0, 64.5, 16.5]) cube([28.0, 3.5, z_in - 16.0]);
            }
            // Labirinto prensa-cabo em S (3 postes)
            translate([100.0, 154.0, 6.0]) cube([4.0, 4.0, z_in - 6.0]);
            translate([108.0, 147.0, 6.0]) cube([4.0, 4.0, z_in - 6.0]);
            translate([116.0, 154.0, 6.0]) cube([4.0, 4.0, z_in - 6.0]);
        }
        // Furos e rasgos de porca cativa da tampa inferior
        for (h = BASE_COVER_HOLES) {
            bx = h[0]; by = h[1];
            translate([bx, by, z0 - 0.5]) cylinder(h=11.5, d=M3_CLEAR_D);
            nh = M3_NUT_AF / 2;
            if (by < BASE_D / 2)
                translate([bx - nh, by - nh, 9.0]) cube([M3_NUT_AF, 12.0, M3_NUT_H]);
            else
                translate([bx - nh, by - 12.0 + nh, 9.0]) cube([M3_NUT_AF, 12.0, M3_NUT_H]);
        }
        // Recorte traseiro cabo USB-C 5V
        translate([PWR_CABLE_X0, BASE_D - WALL - 0.5, PWR_CABLE_Z0 - 0.5])
            cube([PWR_CABLE_X1 - PWR_CABLE_X0, WALL + 1.0, PWR_CABLE_Z1 - PWR_CABLE_Z0 + 0.5]);
        // Guias em L rebaixadas 0.8 mm no Berco QR
        gx0 = QR_CX - QR_TARGET/2; gx1 = QR_CX + QR_TARGET/2;
        gy0 = QR_CY - QR_TARGET/2; gy1 = QR_CY + QR_TARGET/2;
        translate([gx0, gy1, z1 - QR_GROOVE_D])
            cube([gx1 - gx0 + QR_GROOVE_W, QR_GROOVE_W, QR_GROOVE_D + 0.5]);
        translate([gx1, gy0, z1 - QR_GROOVE_D])
            cube([QR_GROOVE_W, gy1 - gy0 + QR_GROOVE_W, QR_GROOVE_D + 0.5]);
        // Passa-cabos no teto da base
        translate([MAST_CABLE_X0, MAST_CABLE_Y0, z_in - 0.5])
            cube([MAST_CABLE_X1 - MAST_CABLE_X0, MAST_CABLE_Y1 - MAST_CABLE_Y0, BASE_TOP_T + 1.0]);
        translate([PANEL_CABLE_X0, PANEL_CABLE_Y0, z_in - 0.5])
            cube([PANEL_CABLE_X1 - PANEL_CABLE_X0, PANEL_CABLE_Y1 - PANEL_CABLE_Y0, BASE_TOP_T + 1.0]);
        // 4 furos M3 Painel + 4 furos M3 Mastro
        for (h = PANEL_MOUNT_HOLES)
            translate([h[0], h[1], z_in - 0.5]) cylinder(h=BASE_TOP_T + 1.0, d=M3_CLEAR_D);
        for (h = MAST_MOUNT_HOLES)
            translate([h[0], h[1], z_in - 0.5]) cylinder(h=BASE_TOP_T + 1.0, d=M3_CLEAR_D);
    }
}

// ============================================================================
// PECA 02: PAINEL FRONTAL 35 deg (CUNHA FECHADA, Z_min = 28.000 EXATO!)
// ============================================================================
module _panel_front_frame() {
    // Transforma coordenadas locais (u=X, v=subindo rampa, w=para dentro) -> globais (X,Y,Z)
    translate([0, PANEL_Y0, PANEL_Z0])
        rotate([-PANEL_ANG_DEG, 0, 0])
            children();
}

module peca_frontal() {
    v_Q0 = (WALL + WALL * PANEL_SIN) / PANEL_COS;
    v_Q3 = (PANEL_Z1 - WALL - PANEL_Z0 + WALL * PANEL_SIN) / PANEL_COS;
    Q0_Y = PANEL_Y0 + v_Q0 * PANEL_SIN + WALL * PANEL_COS;
    Q3_Y = PANEL_Y0 + v_Q3 * PANEL_SIN + WALL * PANEL_COS;

    difference() {
        union() {
            // Casco fechado em cunha (base 100% plana em Z=28.000!)
            difference() {
                rotate([90, 0, 90])
                    linear_extrude(height=BASE_W)
                        polygon([[PANEL_Y0, PANEL_Z0], [PANEL_Y1, PANEL_Z0],
                                 [PANEL_Y1, PANEL_Z1], [PANEL_TOP_Y0, PANEL_Z1]]);
                translate([WALL, 0, 0])
                    rotate([90, 0, 90])
                        linear_extrude(height=BASE_W - 2*WALL)
                            polygon([[Q0_Y, PANEL_Z0 + WALL], [PANEL_Y1 + 1.0, PANEL_Z0 + WALL],
                                     [PANEL_Y1 + 1.0, PANEL_Z1 - WALL], [Q3_Y, PANEL_Z1 - WALL]]);
            }

            // 4 torres M3 CYD (78.0 x 42.0 mm exatos!) + guias plasticas PN532
            _panel_front_frame() {
                for (h = CYD_HOLES_UV) {
                    translate([h[0] - CYD_STANDOFF_W/2, WALL, h[1] - CYD_STANDOFF_W/2])
                        cube([CYD_STANDOFF_W, CYD_STANDOFF_H, CYD_STANDOFF_W]);
                }
                // Moldura de guias PN532 (w: 3.0 -> 7.2)
                difference() {
                    translate([NFC_U0 - 2.0, WALL, NFC_V0 - 2.0])
                        cube([NFC_POCKET_W + 3.5, NFC_RAIL_H - WALL, NFC_POCKET_H + 4.0]);
                    translate([NFC_U0, WALL - 0.5, NFC_V0])
                        cube([NFC_POCKET_W, NFC_RAIL_H - WALL + 1.0, NFC_POCKET_H]);
                }
            }

            // 4 torres M3 de fixacao na base (com bolso de porca M3 cativa no topo!)
            for (h = PANEL_MOUNT_HOLES) {
                translate([h[0] - 4.5, h[1] - 4.5, PANEL_Z0 + WALL])
                    cube([9.0, 9.0, 37.5 - (PANEL_Z0 + WALL)]);
            }

            // Berco vertical DS3231 (aberto em +Y p/ troca da CR2032!)
            difference() {
                translate([RTC_X0 - 2.0, RTC_Y0 - 2.0, RTC_Z0])
                    cube([(RTC_X1 - RTC_X0) + 4.0, (RTC_Y1 - RTC_Y0) + 2.0, RTC_Z1 - RTC_Z0]);
                translate([RTC_X0, RTC_Y0, RTC_Z0 - 0.5])
                    cube([RTC_X1 - RTC_X0, RTC_Y1 - RTC_Y0 + 1.0, RTC_Z1 - RTC_Z0 + 1.0]);
            }

            // 4 bosses traseiros da tampa do painel (R1..R4, TODOS fora da sombra do mastro!)
            for (bx = [42.5, 150.5]) {
                translate([bx, 113.0, PANEL_Z0 + WALL]) cube([6.0, 7.0, 7.0]);
                translate([bx, 113.0, 74.0]) cube([6.0, 7.0, 7.0]);
            }
        }

        // Subtracoes na face inclinada: janela CYD (+5.3 mm), furos CYD, bolso NFC 1.2 mm, USB/SD
        _panel_front_frame() {
            // Janela TFT assimetrica 58.5 x 44.0 mm
            translate([CYD_WIN_U0, -1.0, CYD_WIN_V0])
                cube([CYD_WIN_W, WALL + 2.0, CYD_WIN_H]);
            // Furos piloto M3 nas 4 torres CYD
            for (h = CYD_HOLES_UV) {
                translate([h[0], WALL + CYD_STANDOFF_H - 3.7, h[1]])
                    rotate([-90, 0, 0]) cylinder(h=4.5, d=M3_TAP_D);
            }
            // Bolso interno PN532 deixando parede frontal LISA de EXATOS 1.2 mm!
            translate([NFC_U0, NFC_WALL_T, NFC_V0])
                cube([NFC_POCKET_W, WALL - NFC_WALL_T + 0.5, NFC_POCKET_H]);
            // 2 janelas laterais esquerdas CYD (microSD + Micro-USB / RST / BOOT)
            for (s = CYD_SIDE_SLOTS_VW) {
                translate([-0.5, s[2], s[0]])
                    cube([WALL + 1.0, s[3] - s[2], s[1] - s[0]]);
            }
        }

        // Rasgo de cabos Base <-> Painel
        translate([PANEL_CABLE_X0, PANEL_CABLE_Y0, PANEL_Z0 - 0.5])
            cube([PANEL_CABLE_X1 - PANEL_CABLE_X0, PANEL_CABLE_Y1 - PANEL_CABLE_Y0, WALL + 1.0]);

        // Furos M3 e bolsos de porca M3 cativa das 4 torres do piso
        for (h = PANEL_MOUNT_HOLES) {
            translate([h[0], h[1], PANEL_Z0 - 0.5]) cylinder(h=12.0, d=M3_CLEAR_D);
            translate([h[0] - M3_NUT_AF/2, h[1] - M3_NUT_AF/2, 37.5 - M3_NUT_H])
                cube([M3_NUT_AF, M3_NUT_AF, M3_NUT_H + 0.5]);
        }

        // Furos M3 cegos dos 4 bosses traseiros (R1..R4)
        for (h = PANEL_LID_HOLES_XZ) {
            translate([h[0], 114.2, h[1]])
                rotate([-90, 0, 0]) cylinder(h=6.5, d=M3_TAP_D);
        }
    }
}

// ============================================================================
// PECA 03: BRACO CAMERA ESP32-S3 (d = 175 mm, 161 x 170 x 94 mm, 0% SUPORTES)
// ============================================================================
module peca_braco() {
    zf0 = ARM_Z0;
    zf1 = ARM_Z0 + ARM_FLANGE_H;
    difference() {
        union() {
            // Flange base 42 x 42 x 5 mm (flush em X=0)
            translate([MAST_X0, MAST_Y0, zf0]) cube([MAST_X1 - MAST_X0, MAST_Y1 - MAST_Y0, ARM_FLANGE_H]);
            // Coluna vertical (22 x 22 mm)
            translate([COL_X0, COL_Y0, zf1]) cube([COL_X1 - COL_X0, COL_Y1 - COL_Y0, ARM_BEAM_Z1 - zf1]);
            // Braco horizontal (trecho longo Z=200..222 + apoio sob S3 Z=200..230)
            translate([COL_X0, S3_Y1, S3_Z0]) cube([COL_X1 - COL_X0, COL_Y0 - S3_Y1, ARM_BEAM_Z1 - S3_Z0]);
            translate([COL_X0, S3_Y0, S3_Z0]) cube([COL_X1 - COL_X0, S3_Y1 - S3_Y0, S3_Z1 - S3_Z0]);
            // Nervura diagonal 45 deg no cotovelo (X=0..12, Y=100..134, Z=166..200)
            rotate([90, 0, 90])
                linear_extrude(height=12.0)
                    polygon([[100.0, S3_Z0], [COL_Y0, S3_Z0], [COL_Y0, 166.0]]);
            // Reforco 45 deg na base da coluna (+X)
            translate([COL_X1, 138.0, zf1])
                rotate([90, 0, 0])
                    translate([0, 0, -14.0])
                        linear_extrude(height=14.0)
                            polygon([[0, 0], [6.0, 0], [0, 6.0]]);
            // Cabecote S3 (72 x 44 x 30 mm externo -> 66 x 38 x 26 interno)
            translate([S3_X0, S3_Y0, S3_Z0]) cube([S3_X1 - S3_X0, S3_Y1 - S3_Y0, S3_Z1 - S3_Z0]);
            // 4 abas externas superiores p/ tampa S3 (com chanfros 45 deg em -X)
            for (h = S3_LID_HOLES_XY) {
                tx = h[0]; ty = h[1];
                ax0 = tx - 5.0; ax1 = tx + 5.0;
                ch_dx = min(6.0, ax0 - COL_X1);
                if (ty < QR_CY) {
                    translate([ax0, S3_TAB_Y0, 224.0]) cube([10.0, S3_Y0 - S3_TAB_Y0, 6.0]);
                    translate([0, 0, 224.0]) linear_extrude(height=6.0)
                        polygon([[ax0 - ch_dx, S3_Y0], [ax0, S3_Y0], [ax0, S3_TAB_Y0]]);
                } else {
                    translate([ax0, S3_Y1, 224.0]) cube([10.0, S3_TAB_Y1 - S3_Y1, 6.0]);
                    translate([0, 0, 224.0]) linear_extrude(height=6.0)
                        polygon([[ax0 - ch_dx, S3_Y1], [ax0, S3_TAB_Y1], [ax0, S3_Y1]]);
                }
            }
        }
        // Cavidade interna S3 (66 x 38 x 26 mm)
        translate([S3_CAV_X0, S3_CAV_Y0, S3_CAV_Z0])
            cube([S3_CAV_W, S3_CAV_D, S3_CAV_H + 1.0]);
        // Canaleta continua 10 x 10 mm + portal p/ S3 + 3 pares de entalhes p/ abracadeira
        translate([CH_X0, CH_Y0, zf0 - 0.5]) cube([CH_X1 - CH_X0 + 0.5, CH_Y1 - CH_Y0, 218.0 - zf0 + 0.5]);
        translate([CH_X0, 28.0, 208.0]) cube([CH_X1 - CH_X0 + 0.5, CH_Y1 - 28.0, 10.0]);
        translate([S3_X0 - 0.5, 28.0, 208.0]) cube([WALL + 1.0, 10.0, 10.0]);
        for (zc = [95.0, 135.0, 175.0]) {
            translate([18.0, COL_Y0 - 0.5, zc]) cube([5.0, CH_Y0 - COL_Y0 + 1.0, 3.0]);
            translate([18.0, CH_Y1 - 0.5, zc]) cube([5.0, COL_Y1 - CH_Y1 + 1.0, 3.0]);
        }
        // 4 furos M3 externos do flange
        for (h = MAST_MOUNT_HOLES)
            translate([h[0], h[1], zf0 - 0.5]) cylinder(h=ARM_FLANGE_H + 1.0, d=M3_CLEAR_D);
        // Janela lateral direita USB-C + BOOT
        translate([S3_CAV_X1 - 0.5, S3_USB_Y0, S3_USB_Z0])
            cube([WALL + 1.0, S3_USB_Y1 - S3_USB_Y0, S3_Z1 - S3_USB_Z0 + 1.0]);
        // Venezianas termicas (< 2.0 mm) nas faces -Y e +Y
        for (i = [0:5]) {
            vx0 = 36.0 + i * 7.5;
            translate([vx0, S3_Y0 - 0.5, 211.0]) cube([VENT_SLOT_W, WALL + 1.0, 12.0]);
            translate([vx0, S3_CAV_Y1 - 0.5, 211.0]) cube([VENT_SLOT_W, WALL + 1.0, 12.0]);
        }
        // Furos M3 das 4 abas da tampa S3
        for (h = S3_LID_HOLES_XY)
            translate([h[0], h[1], 223.5]) cylinder(h=7.0, d=M3_TAP_D);
        // Abertura optica conica 45 deg anti-vinhetamento (O18 em Z=200 -> O10 em Z=204)
        translate([QR_CX, QR_CY, S3_Z0 - 0.05])
            cylinder(h=S3_FLOOR_T + 0.1, d1=CONE_BOT_D, d2=CONE_TOP_D);
        // 2 furos LED 5 mm obliquos a 45 deg (iluminacao anti-glare)
        hull() {
            translate([QR_CX - LED_OFFSET_X, QR_CY, S3_CAV_Z0 + 0.1]) cylinder(h=0.1, d=LED_HOLE_D);
            translate([QR_CX - LED_OFFSET_X + S3_FLOOR_T, QR_CY, S3_Z0 - 0.1]) cylinder(h=0.1, d=LED_HOLE_D);
        }
        hull() {
            translate([QR_CX + LED_OFFSET_X, QR_CY, S3_CAV_Z0 + 0.1]) cylinder(h=0.1, d=LED_HOLE_D);
            translate([QR_CX + LED_OFFSET_X - S3_FLOOR_T, QR_CY, S3_Z0 - 0.1]) cylinder(h=0.1, d=LED_HOLE_D);
        }
    }
    // Colar optico interno 8.4 x 8.4 mm + prateleira O8.0 + rampa 45 deg em -X
    difference() {
        union() {
            ho = COLLAR_INNER/2 + COLLAR_WALL;
            translate([QR_CX - ho, QR_CY - ho, S3_CAV_Z0])
                cube([2*ho, 2*ho, COLLAR_Z1 - S3_CAV_Z0]);
            // Rampa 45 deg em -X p/ 0 suportes ao imprimir deitado em X=0
            translate([QR_CX - ho, QR_CY + ho, S3_CAV_Z0])
                rotate([90, 0, 0])
                    linear_extrude(height=2*ho)
                        polygon([[-4.5, 0], [0, 0], [0, 4.5]]);
        }
        translate([QR_CX, QR_CY, S3_CAV_Z0 - 0.5]) cylinder(h=2.0, d=COLLAR_SEAT_D);
        translate([QR_CX - COLLAR_INNER/2, QR_CY - COLLAR_INNER/2, COLLAR_SEAT_Z1])
            cube([COLLAR_INNER, COLLAR_INNER, COLLAR_Z1 - COLLAR_SEAT_Z1 + 1.0]);
    }
    // Chanfros 45 deg internos sob os batentes da janela USB-C (0 suportes em X=0)
    translate([83.0, S3_CAV_Y0, S3_CAV_Z0])
        linear_extrude(height=S3_Z1 - S3_CAV_Z0)
            polygon([[0, 0], [8.0, 0], [8.0, 8.0]]);
    translate([83.0, S3_CAV_Y1, S3_CAV_Z0])
        linear_extrude(height=S3_Z1 - S3_CAV_Z0)
            polygon([[0, 0], [8.0, -8.0], [8.0, 0]]);
    // Chanfro inferior 45 deg abaixo da janela USB-C (Z=204..207, X=88..91, Y=22..44)
    translate([88.0, S3_USB_Y1, S3_CAV_Z0])
        rotate([90, 0, 0])
            linear_extrude(height=S3_USB_Y1 - S3_USB_Y0)
                polygon([[0, 0], [3.0, 0], [3.0, 3.0]]);
}

// ============================================================================
// PECA 04: PEDESTAL DO MASTRO (42 x 42 x 32 mm + 8 PORCAS M3 CATIVAS)
// ============================================================================
module peca_pedestal() {
    difference() {
        translate([MAST_X0, MAST_Y0, PEDESTAL_Z0])
            cube([MAST_X1 - MAST_X0, MAST_Y1 - MAST_Y0, PEDESTAL_Z1 - PEDESTAL_Z0]);
        // Conduto central 16 x 16 mm
        translate([MAST_CABLE_X0, MAST_CABLE_Y0, PEDESTAL_Z0 - 0.5])
            cube([MAST_CABLE_X1 - MAST_CABLE_X0, MAST_CABLE_Y1 - MAST_CABLE_Y0, PEDESTAL_Z1 - PEDESTAL_Z0 + 1.0]);
        // 4 furos M3 + 8 rasgos laterais de porcas M3 cativas
        nh = M3_NUT_AF / 2;
        for (h = MAST_MOUNT_HOLES) {
            mx = h[0]; my = h[1];
            translate([mx, my, PEDESTAL_Z0 - 0.5]) cylinder(h=PEDESTAL_Z1 - PEDESTAL_Z0 + 1.0, d=M3_CLEAR_D);
            nx0 = (mx < MAST_CX) ? MAST_X0 - 0.5 : mx - nh;
            nw  = (mx < MAST_CX) ? (mx + nh - MAST_X0 + 0.5) : (MAST_X1 - (mx - nh) + 0.5);
            translate([nx0, my - nh, 33.0]) cube([nw, M3_NUT_AF, M3_NUT_H]);
            translate([nx0, my - nh, 52.0]) cube([nw, M3_NUT_AF, M3_NUT_H]);
        }
    }
}

// ============================================================================
// PECA 05: TAMPA INFERIOR (PES SILICONE O12 + ORELHAS DE BANCADA)
// ============================================================================
module peca_tampa_inf() {
    difference() {
        union() {
            cube([BASE_W, BASE_D, COVER_T]);
            translate([-EAR_PROTRUDE, EAR_Y0, 0]) cube([EAR_PROTRUDE, EAR_Y1 - EAR_Y0, COVER_T]);
            translate([BASE_W, EAR_Y0, 0]) cube([EAR_PROTRUDE, EAR_Y1 - EAR_Y0, COVER_T]);
        }
        for (e = EAR_HOLES)
            translate([e[0], e[1], -0.5]) cylinder(h=COVER_T + 1.0, d=EAR_HOLE_D);
        for (f = FEET_XY)
            translate([f[0], f[1], -0.5]) cylinder(h=FOOT_DEPTH + 0.5, d=FOOT_DIA);
        for (h = BASE_COVER_HOLES)
            translate([h[0], h[1], -0.5]) cylinder(h=COVER_T + 1.0, d=M3_CLEAR_D);
    }
}

// ============================================================================
// PECA 06: TAMPA TRASEIRA DO PAINEL (RETENTOR PN532 + SPEAKER + VENTILACAO)
// ============================================================================
module peca_tampa_painel() {
    difference() {
        union() {
            translate([PANEL_X0, PANEL_Y1, PANEL_Z0])
                cube([PANEL_X1 - PANEL_X0, COVER_T, PANEL_Z1 - PANEL_Z0]);
            // 2 dedos retentores internos do PN532
            for (r = NFC_RETAINERS_XZ)
                translate([r[0], NFC_RETAINER_Y0, r[2]])
                    cube([r[1] - r[0], PANEL_Y1 - NFC_RETAINER_Y0, r[3] - r[2]]);
            // Anel interno do Mini Alto-Falante 8 ohm O24 mm
            translate([SPK_CX - SPK_BOX_HALF, PANEL_Y1 - 5.0, SPK_CZ - SPK_BOX_HALF])
                cube([2*SPK_BOX_HALF, 5.0, 2*SPK_BOX_HALF]);
        }
        // Cavidade speaker O24.6 mm
        translate([SPK_CX, PANEL_Y1 - 5.5, SPK_CZ])
            rotate([-90, 0, 0]) cylinder(h=5.6, d=SPK_DIA + 0.6);
        // Grade acustica (< 2.0 mm)
        for (k = [-2:2]) {
            hw = (abs(k) <= 1) ? 9.0 : 6.0;
            translate([SPK_CX - hw, PANEL_Y1 - 0.5, SPK_CZ + k*4.0 - VENT_SLOT_W/2])
                cube([2*hw, COVER_T + 1.0, VENT_SLOT_W]);
        }
        // Venezianas termicas (< 2.0 mm)
        for (i = [0:5])
            translate([93.0 + i*4.4, PANEL_Y1 - 0.5, 56.0])
                cube([VENT_SLOT_W, COVER_T + 1.0, 16.0]);
        // 4 furos M3 (TODOS em X > 42 -> livres do mastro!)
        for (h = PANEL_LID_HOLES_XZ)
            translate([h[0], PANEL_Y1 - 0.5, h[1]])
                rotate([-90, 0, 0]) cylinder(h=COVER_T + 1.0, d=M3_CLEAR_D);
    }
}

// ============================================================================
// PECA 07: TAMPA SUPERIOR S3 (VENEZIANAS TERMICAS < 2 mm)
// ============================================================================
module peca_tampa_s3() {
    difference() {
        union() {
            translate([S3_X0, S3_Y0, S3_LID_Z0])
                cube([S3_X1 - S3_X0, S3_Y1 - S3_Y0, COVER_T]);
            for (h = S3_LID_HOLES_XY) {
                tx = h[0]; ty = h[1];
                if (ty < QR_CY)
                    translate([tx - 5.0, S3_TAB_Y0, S3_LID_Z0]) cube([10.0, S3_Y0 - S3_TAB_Y0, COVER_T]);
                else
                    translate([tx - 5.0, S3_Y1, S3_LID_Z0]) cube([10.0, S3_TAB_Y1 - S3_Y1, COVER_T]);
            }
        }
        for (h = S3_LID_HOLES_XY)
            translate([h[0], h[1], S3_LID_Z0 - 0.5]) cylinder(h=COVER_T + 1.0, d=M3_CLEAR_D);
        for (i = [0:6])
            translate([37.0 + i*6.5, QR_CY - 12.0, S3_LID_Z0 - 0.5])
                cube([VENT_SLOT_W, 24.0, COVER_T + 1.0]);
    }
}

// ============================================================================
// SELETOR DE EXPORTACAO
// ============================================================================
if (part == "base")         peca_base();
if (part == "frontal")      peca_frontal();
if (part == "braco")        peca_braco();
if (part == "pedestal")     peca_pedestal();
if (part == "tampa_inf")    peca_tampa_inf();
if (part == "tampa_painel") peca_tampa_painel();
if (part == "tampa_s3")     peca_tampa_s3();
if (part == "montado") {
    color("#334155") peca_base();
    color("#1e40af") peca_frontal();
    color("#0f766e") peca_braco();
    color("#115e59") peca_pedestal();
    color("#475569") peca_tampa_inf();
    color("#1d4ed8") peca_tampa_painel();
    color("#14b8a6") peca_tampa_s3();
}
