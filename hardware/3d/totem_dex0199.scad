// ============================================================================
// DEX0199 - Gabinete Totem de Bancada (PROTOTIPO REVISADO v0.3)
// Todas as medidas estao em milimetros (mm).
// ATENCAO: Confira as dimensoes reais do seu lote de placas com um paquimetro
// antes da impressao definitiva!
//
// Novidades da v0.3 (Trilhas de Cabos + Revisao Mecanica + Etiquetas 3D):
//   + 7 trilhas fisicas nomeadas (T1..T7) com muretas guia p/ todos os cabos:
//       T1: 12V_IN (Jack P4 -> Fusivel 2A -> D1)       [cabos C01..C03]
//       T2: BAT    (6xAA -> Chave KCD1 -> D2)          [cabos C04..C06]
//       T3: S3-5V  (Placa Energia -> passa-cabo mastro)[cabos C09..C10]
//       T4: MASTRO (Subida interna ate ESP32-S3-CAM)   [cabos C09..C10]
//       T5: CYD-5V (Subida 5.0V -> CYD P1 VIN/GND)     [cabos C07..C08]
//       T6: LED    (12V + R1k -> LED verde 5mm painel) [cabos C11..C12]
//       T7: I2C    (3.3V separado: CYD CN1/PN532/RTC)  [cabos C13..C20]
//   + Corredor central ampliado de 3 mm para 8 mm (PWR X=86..140, RTC X=86..130)
//   + Rasgo de saida de fios (12x10 mm) na parede traseira da guia 6xAA
//   + 3 alcas internas p/ abracadeira nylon (Z1=I2C, Z2=S3-5V, Z3=12V/BAT)
//   + Correcao estrutural: abertura de fiacao ajustada (X=20..150, Y=108..154)
//     para os 4 furos M3 do painel (X=14/156, Y=104/158) terem plastico solido!
//   + Clips internos de cabo no painel inclinado (T5, T6, T7 longe da antena NFC)
//   + Gravacoes de texto em relevo/baixo-relevo nas 4 pecas (identificacao 3D)
//
// Documentacao completa de pinagem e chicotes: docs/hardware/cabos_e_conexoes.md
//
// Peca selecionada para exportar STL no OpenSCAD:
//   "montado" -> visao geral montada (nao imprimir junto)
//   "base"    -> Peca 01: Base + Berco QR + Caneta + Trilhas T1/T2/T3/T7
//   "frontal" -> Peca 02: Painel 35° (CYD + NFC + LED) + Guias T5/T6/T7
//   "braco"   -> Peca 03: Braco Camera ESP32-S3 + Trilha T4 (foco 145 mm)
//   "tampa"   -> Peca 04: Tampa Traseira + Cortes + Gravacoes externas
// ============================================================================

part = "montado"; // [montado, base, frontal, braco, tampa]
$fn = 36;

// --- Parametros Gerais (mm) ---
BASE_W = 170.0;      // Largura total (X)
BASE_D = 175.0;      // Profundidade total (Y)
BASE_H = 52.0;       // Altura da base (Z) - comporta 6xAA 3x2 (29 mm) + folga
WALL   = 3.0;        // Espessura padrao das paredes

// --- Trilhas de Cabos (muretas guia internas) ---
CH_WALL = 1.6;       // Espessura da mureta guia
CH_H    = 5.5;       // Altura da mureta guia no piso

// --- Berco QR (frente da base) ---
QR_PAD_W    = 90.0;
QR_PAD_D    = 90.0;
QR_CENTER_X = 76.0;
QR_CENTER_Y = 48.0;
QR_RIM_H    = 3.0;
QR_NOTCH_W  = 32.0;  // Recorte frontal de dedo para retirar cartoes finos

// --- Suporte Caneta Stylus CYD (tipo loteria - aba esquerda) ---
PEN_X        = 15.0;
PEN_Y        = 34.0;
PEN_ID       = 10.0;
PEN_OD       = 16.0;
PEN_DEPTH_IN = 26.0;
PEN_COLLAR_H = 12.0;
TETHER_Y     = 60.0;
TETHER_HOLE  = 5.0;

// --- Pes Antiderrapantes (rebaixos no fundo p/ silicone/EVA) ---
FOOT_DIA   = 14.0;
FOOT_DEPTH = 1.5;

// --- Baias Internas da Base (v0.3: corredor central 8 mm em X=78..86!) ---
// Baia 6xAA empilhado 3x2 (~58x48x29 mm) OU 4xAA (~63x58x16 mm)
// Posicionada em Y=90..154 -> 18 mm livres atras p/ Jack P4 e chave KCD1!
BAT_X = 8.0;   BAT_Y = 90.0;   BAT_W = 66.0;  BAT_D = 60.0;  BAT_H = 32.0;
// Placa Energia v0.3 (54x38 mm em X=86..140, Y=100..138 -> M3: 48x32)
PWR_X = 86.0;  PWR_Y = 100.0;  PWR_W = 54.0;  PWR_D = 38.0;
// Modulo RTC DS3231 (40x24 mm util, guias 44x2 em X=86..130, Y=144..172)
RTC_X = 86.0;  RTC_Y = 144.0;  RTC_W = 40.0;  RTC_D = 24.0;

// --- Painel Frontal Inclinado (CYD + PN532 + LED Energia) ---
PANEL_ANG = -35.0;
PANEL_W   = 164.0;
PANEL_H   = 76.0;
PANEL_D   = 26.0;

CYD_PCB_W   = 88.0;  CYD_PCB_H   = 52.0;
CYD_WIN_W   = 60.0;  CYD_WIN_H   = 45.0;
CYD_HOLE_DX = 80.0;  CYD_HOLE_DY = 44.0;

NFC_PCB_W = 44.5;    NFC_PCB_H = 42.0;
NFC_WALL  = 1.6;
LED_DIA   = 5.2;

// --- Braco da Camera ESP32-S3 ---
CAM_HEIGHT_ABOVE_PAD = 145.0;
ARM_BASE_X = 142.0;
ARM_BASE_Y = 34.0;
ARM_W = 24.0;
ARM_D = 28.0;
// Alojamento ampliado (60x30x23 mm interno): comporta Freenove/N16R8 e XIAO
S3_BOX_W = 66.0;     S3_BOX_D = 36.0;  S3_BOX_H = 26.0;
LENS_DIA = 10.0;
LENS_OFFSET_X = 0.0; // Ajuste se a lente da sua placa S3 for deslocada em X

// ============================================================================
module m3_boss(h, od=7.0, id=2.8) {
    difference() {
        cylinder(h=h, d=od);
        translate([0, 0, -0.5]) cylinder(h=h+1.0, d=id);
    }
}

module ziptie_anchor(rot_z=0) {
    // Alca interna impressa para abracadeira nylon (alivio de tensao dos cabos)
    rotate([0, 0, rot_z])
    difference() {
        cube([10.0, 5.5, 6.8], center=false);
        translate([2.3, -0.5, 0.0]) cube([5.4, 6.5, 3.8]);
    }
}

module cable_clip_wall(w=8.0, d=6.0, h=5.0) {
    // Gancho em L interno para prender fios na parede do painel inclinado
    cube([w, d, 1.8]);
    translate([0, d - 1.8, 0]) cube([w, 1.8, h]);
}

module label_text(txt, size=3.4, h=0.6) {
    linear_extrude(height=h)
        text(txt, size=size, font="Liberation Sans:style=Bold", halign="center", valign="center");
}

module peca_base() {
    difference() {
        union() {
            // Casco principal da base (aberto atras para a tampa)
            difference() {
                cube([BASE_W, BASE_D, BASE_H]);
                // Cavidade interna (piso=WALL, frente/laterais=WALL, teto sob berco=WALL)
                translate([WALL, WALL, WALL])
                    cube([BASE_W - 2*WALL, BASE_D - WALL + 0.5, BASE_H - 2*WALL]);
                // Abertura superior traseira p/ fiacao (X=20..150, Y=108..154 -> 130x46 mm)
                // Deixa plastico SOLIDO sob os 4 parafusos M3 do painel (X=14/156, Y=104/158)!
                translate([20, 108, BASE_H - WALL - 0.5])
                    cube([BASE_W - 40, 46, WALL + 1.5]);
            }

            // Batente elevado ao redor do Berco QR (90x90 mm centrado em QR_CENTER)
            difference() {
                translate([QR_CENTER_X - QR_PAD_W/2 - 3, QR_CENTER_Y - QR_PAD_D/2 - 3, BASE_H])
                    cube([QR_PAD_W + 6, QR_PAD_D + 6, QR_RIM_H]);
                translate([QR_CENTER_X - QR_PAD_W/2, QR_CENTER_Y - QR_PAD_D/2, BASE_H - 0.5])
                    cube([QR_PAD_W, QR_PAD_D, QR_RIM_H + 1.0]);
                // Recorte frontal de dedo (32 mm) para retirar cartoes/etiquetas finas
                translate([QR_CENTER_X - QR_NOTCH_W/2, -0.5, BASE_H - 0.5])
                    cube([QR_NOTCH_W, 4.0, QR_RIM_H + 1.0]);
            }

            // Coldre tubular da caneta stylus CYD (aba esquerda - tipo loteria)
            translate([PEN_X, PEN_Y, BASE_H - PEN_DEPTH_IN - 3.0])
                cylinder(h=PEN_DEPTH_IN + PEN_COLLAR_H + 3.0, d=PEN_OD);

            // Olhal / alca anti-perda para cordao espiral da caneta stylus
            difference() {
                translate([PEN_X - 7.0, TETHER_Y - 4.0, BASE_H])
                    cube([14.0, 8.0, 12.0]);
                translate([PEN_X, TETHER_Y - 5.0, BASE_H + 6.5])
                    rotate([-90, 0, 0]) cylinder(h=10.0, d=TETHER_HOLE);
            }

            // Guias internas da baia de pilhas 6xAA (3x2, H=9 mm) com RASGO DE SAIDA p/ KCD1!
            difference() {
                translate([BAT_X, BAT_Y, WALL]) {
                    cube([BAT_W + 4, 2, 9]);                              // frente (Y=90..92)
                    translate([0, BAT_D + 2, 0]) cube([BAT_W + 4, 2, 9]); // tras (Y=152..154)
                    cube([2, BAT_D + 4, 9]);                              // esq
                    translate([BAT_W + 2, 0, 0]) cube([2, BAT_D + 4, 9]); // dir
                }
                // Rasgo 12x7 mm em X=53..65, Y=152..154 (saida cabos C04/C06 -> Trilha T2)
                translate([53, BAT_Y + BAT_D + 1.5, WALL + 2.0])
                    cube([12.0, 3.0, 8.0]);
            }

            // 4 suportes M3 para placa de energia v0.3 (X=86..140, Y=100..138 -> 48x32)
            for (dx = [0, PWR_W - 6], dy = [0, PWR_D - 6])
                translate([PWR_X + 3 + dx, PWR_Y + 3 + dy, WALL])
                    m3_boss(6, od=6.0, id=2.4);

            // Guias para modulo RTC DS3231 (X=86..130, Y=144..172)
            translate([RTC_X, RTC_Y, WALL]) {
                cube([RTC_W + 4, 2, 6]);
                translate([0, RTC_D + 2, 0]) cube([RTC_W + 4, 2, 6]);
            }

            // ================================================================
            // TRILHAS FISICAS DE CABOS NO PISO DA BASE (Z = WALL)
            // ================================================================
            // T1 (12V_IN: C01..C03) — espaco traseiro 18 mm atras da baia 6xAA (Y=154..172)
            //   com folga para corpo do Jack P4 e terminais da chave KCD1!
            //   Mureta guia do corredor central (X=78..86 -> 8 mm livre p/ T1 + T2)
            translate([84.4, 100, WALL]) cube([CH_WALL, 66, CH_H]);

            // T3 (S3_5V: C09/C10) — canaleta em U (7 mm livre: X=150.5..157.5, Y=53..114)
            translate([148.9, 53, WALL]) cube([CH_WALL, 55, CH_H]); // parede esq T3
            translate([157.5, 53, WALL]) cube([CH_WALL, 65, CH_H]); // parede dir T3
            // Curva de saida da Placa Energia (X=140..157.5, Y=108..118)
            translate([140.0, 108, WALL]) cube([10.5, CH_WALL, CH_H]);
            translate([140.0, 118, WALL]) cube([19.1, CH_WALL, CH_H]);

            // T5 (CYD_5V: C07/C08) — mureta guia frontal da placa energia (Y=93..100)
            translate([96.0, 92.5, WALL]) cube([16.0, CH_WALL, CH_H]);

            // T7 (I2C 3.3V: C17..C20) — canaleta em U saindo do RTC (X=130..149, Y=151..161)
            translate([130.0, 150.0, WALL]) cube([18.0, CH_WALL, CH_H]);
            translate([130.0, 160.0, WALL]) cube([18.0, CH_WALL, CH_H]);

            // 3 alcas internas p/ abracadeira nylon (zip-tie) — alivio de tensao
            translate([134, 152.8, WALL]) ziptie_anchor(0);    // Z1: chicote I2C (T7)
            translate([148.5, 83, WALL])  ziptie_anchor(0);    // Z2: chicote S3-5V (T3)
            translate([84.0, 138, WALL])  ziptie_anchor(90);   // Z3: entrada 12V/BAT (X=78.5..84.0)

            // Base reforcada sob flange externo do braco da camera (Y=24..72)
            translate([ARM_BASE_X - 4, ARM_BASE_Y - 10, BASE_H - 6])
                cube([ARM_W + 5, ARM_D + 20, 6]);

            // 4 torres M3 para fixar a tampa traseira (Y=166..172, sem sobrepor a tampa!)
            for (px = [8, BASE_W - 8], py = [BASE_D - WALL - 6])
                for (pz = [8, BASE_H - 8])
                    translate([px, py, pz]) rotate([-90, 0, 0]) m3_boss(6, od=7.0, id=2.6);

            // ================================================================
            // GRAVACOES DE IDENTIFICACAO EM RELEVO NO PISO INTERNO (0.6 mm)
            // ================================================================
            translate([43, 122, WALL]) label_text("6xAA (C04-C06)", 4.2, 0.6);
            translate([113, 119, WALL]) label_text("PWR 5.0V", 4.4, 0.6);
            translate([108, 158, WALL]) label_text("RTC I2C", 3.6, 0.6);
            translate([81.5, 118, WALL]) rotate([0, 0, 90]) label_text("T1/T2", 2.8, 0.6);
            translate([144, 78, WALL]) rotate([0, 0, 90]) label_text("T3:S3-5V (C09/10)", 3.0, 0.6);
            translate([104, 88, WALL]) label_text("T5:CYD-5V", 3.0, 0.6);
            translate([139, 165, WALL]) label_text("T7:I2C", 2.8, 0.6);
            // Gravacao discreta na mesa superior ao lado do porta-caneta
            translate([15, 18, BASE_H]) label_text("CANETA", 2.8, 0.4);
        }

        // Cavidade interna do porta-caneta stylus (Ø10 mm + boca chanfrada + dreno Ø3)
        translate([PEN_X, PEN_Y, BASE_H - PEN_DEPTH_IN])
            cylinder(h=PEN_DEPTH_IN + PEN_COLLAR_H + 1.0, d=PEN_ID);
        translate([PEN_X, PEN_Y, BASE_H + PEN_COLLAR_H - 2.0])
            cylinder(h=2.5, d1=PEN_ID, d2=PEN_ID + 3.0);
        translate([PEN_X, PEN_Y, BASE_H - PEN_DEPTH_IN - 4.0])
            cylinder(h=5.0, d=3.0);

        // Passa-cabo interno do braco da camera para dentro da base (10x10 mm)
        translate([ARM_BASE_X + 7, ARM_BASE_Y + 9, BASE_H - 12])
            cube([10, 10, 14]);

        // 4 furos M3 externos para fixacao do braco da camera (X=146/162, Y=28/68 — 16x40 mm)
        for (px = [ARM_BASE_X + 4, ARM_BASE_X + ARM_W - 4], py = [ARM_BASE_Y - 6, ARM_BASE_Y + ARM_D + 6])
            translate([px, py, BASE_H - 10])
                cylinder(h=12, d=3.2);

        // 4 furos M3 de fixacao do painel frontal (EM PLASTICO SOLIDO: X=14/156, Y=104/158!)
        for (px = [14, BASE_W - 14], py = [104, 158])
            translate([px, py, BASE_H - 8]) cylinder(h=10, d=3.2);

        // 4 rebaixos inferiores p/ pes antiderrapantes (silicone/EVA Ø14x1.5 mm)
        for (fx = [18, BASE_W - 18], fy = [18, BASE_D - 18])
            translate([fx, fy, -0.2]) cylinder(h=FOOT_DEPTH + 0.2, d=FOOT_DIA);
    }
}

module peca_frontal() {
    // Caixa inclinada 35° com CYD (esq), PN532 NFC (dir), LED e guias T5/T6/T7
    // Y=96.5 garante folga de 0.5 mm em relacao ao batente traseiro do berco QR (Y=96.0)
    translate([3, 96.5, BASE_H]) {
        // Flange inferior (X global 3..167, Y global 96.5..166.0)
        difference() {
            cube([PANEL_W, 69.5, WALL]);
            // Abertura central de fiacao (alinhada com a base: X global 20..150, Y 108..154)
            translate([17, 11.5, -0.5]) cube([PANEL_W - 34, 46, WALL + 1.0]);
            // Furos M3 em X global 14, 156 | Y global 104, 158
            for (px = [11, PANEL_W - 11], py = [7.5, 61.5])
                translate([px, py, -0.5]) cylinder(h=WALL + 1.0, d=3.4);
        }

        // Corpo inclinado em -35°, recortado em Z >= WALL para nao invadir a base
        intersection() {
            translate([-1, -1, WALL]) cube([PANEL_W + 2, 75, 100]);
            translate([0, 0, WALL])
            rotate([PANEL_ANG, 0, 0]) {
                difference() {
                    cube([PANEL_W, PANEL_D, PANEL_H]);
                    // Cavidade traseira para placas e fios
                    translate([WALL, WALL, WALL])
                        cube([PANEL_W - 2*WALL, PANEL_D - WALL + 1.0, PANEL_H - 2*WALL]);

                    // Janela da tela TFT 2.8" (CYD a esquerda: 60x45 mm)
                    translate([10 + (CYD_PCB_W - CYD_WIN_W)/2, -0.5, 12 + (CYD_PCB_H - CYD_WIN_H)/2])
                        cube([CYD_WIN_W, WALL + 1.5, CYD_WIN_H]);

                    // Rebaixo interno (-1.2 mm) para aliviar pressao na borda do touch
                    translate([10, WALL - 1.2, 12])
                        cube([CYD_PCB_W, 2.0, CYD_PCB_H]);

                    // Rebaixo frontal fino (1.6 mm PLA) na area da antena PN532 (direita)
                    translate([106, -0.5, 16])
                        cube([NFC_PCB_W, WALL - NFC_WALL + 0.5, NFC_PCB_H]);

                    // Furo LED 5 mm indicador de tomada (acima da zona NFC)
                    translate([128.25, -0.5, 66.5])
                        rotate([-90, 0, 0]) cylinder(h=WALL + 1.5, d=LED_DIA);

                    // Gravacao discreta externa (0.4 mm baixo-relevo) "12V" ao lado do LED
                    translate([141, 0.35, 66.5])
                        rotate([90, 0, 0]) label_text("12V", 3.2, 0.5);
                }

                // 4 torres M3 para fixar a placa CYD por dentro (80x44 mm, usar parafusos M3x6!)
                // Ancoradas no fundo do rebaixo (Y=WALL-1.2=1.8 mm, h=6.2 mm -> face em Y=8.0)
                for (dx = [0, CYD_HOLE_DX], dy = [0, CYD_HOLE_DY])
                    translate([14 + dx, WALL - 1.2, 16 + dy])
                        rotate([-90, 0, 0]) m3_boss(6.2, od=6.0, id=2.6);

                // Guias para encaixe do PN532 V3 (vao livre 42.5 mm > PCB 42.0 mm, sem metal)
                translate([105, WALL, 15]) {
                    cube([NFC_PCB_W + 2, 6, 2]);
                    translate([0, 0, NFC_PCB_H + 2.5]) cube([NFC_PCB_W + 2, 6, 2]);
                }

                // ============================================================
                // CLIPS INTERNOS DE TRILHAS DE CABOS NO PAINEL (T5, T6, T7)
                // ============================================================
                // T5: guia inferior p/ cabo 5.0V da CYD (z=7.0, d=6.0, h=4.5 -> livre do corte -35° e PCB)
                translate([86, WALL, 7.0]) cable_clip_wall(10, 6.0, 4.5);
                // T7: guia horizontal I2C entre CYD CN1 e PN532 (abaixo da antena!)
                translate([98, WALL, 8.0]) cable_clip_wall(10, 6.0, 5.0);
                translate([124, WALL, 8.0]) cable_clip_wall(10, 6.0, 5.0);
                // T6: guia lateral direita p/ cabo do LED verde 5mm (C11/C12)
                translate([153, WALL, 36.0]) cable_clip_wall(7, 8, 5);
                translate([153, WALL, 58.0]) cable_clip_wall(7, 8, 5);

                // Gravacoes internas de referencia dos conectores (fundidas em Y=WALL)
                translate([54, WALL, 68.5]) rotate([90, 0, 180]) label_text("CYD P1:5V CN1:I2C", 3.0, 0.5);
                translate([128, WALL, 6.0]) rotate([90, 0, 180]) label_text("T7:I2C", 2.8, 0.5);
                translate([156, WALL, 48.0]) rotate([90, 0, 180]) label_text("T6", 2.8, 0.5);
            }
        }
    }
}

module peca_braco() {
    MAST_H = CAM_HEIGHT_ABOVE_PAD;
    HEAD_Z = MAST_H;
    SPAN_X = (ARM_BASE_X + ARM_W/2) - QR_CENTER_X;

    difference() {
        union() {
            // Flange de fixacao na base com abas externas acessiveis (Y=24..72 -> 32x48 mm)
            translate([ARM_BASE_X - 4, ARM_BASE_Y - 10, BASE_H])
                cube([ARM_W + 8, ARM_D + 20, 4]);

            // Coluna vertical (Mastro)
            translate([ARM_BASE_X, ARM_BASE_Y, BASE_H])
                cube([ARM_W, ARM_D, MAST_H + 16]);

            // Braco horizontal ate o centro do berco QR
            translate([QR_CENTER_X - S3_BOX_W/2, ARM_BASE_Y, BASE_H + HEAD_Z])
                cube([SPAN_X + S3_BOX_W/2 + ARM_W/2, ARM_D, 16]);

            // Alojamento superior da ESP32-S3 + Camera
            translate([QR_CENTER_X - S3_BOX_W/2, QR_CENTER_Y - S3_BOX_D/2, BASE_H + HEAD_Z])
                cube([S3_BOX_W, S3_BOX_D, S3_BOX_H]);
        }

        // TRILHA T4: Canaleta interna 5.0V/GND (C09/C10) subindo pelo mastro ate S3
        translate([ARM_BASE_X + 7, ARM_BASE_Y + 9, BASE_H - 0.5])
            cube([10, 10, MAST_H + 12]);
        translate([QR_CENTER_X + S3_BOX_W/2 - 5, ARM_BASE_Y + 9, BASE_H + HEAD_Z + 4])
            cube([(ARM_BASE_X + 17) - (QR_CENTER_X + S3_BOX_W/2 - 5), 10, 8]);

        // Cavidade interna da ESP32-S3 (60x30x23 mm)
        translate([QR_CENTER_X - S3_BOX_W/2 + WALL, QR_CENTER_Y - S3_BOX_D/2 + WALL, BASE_H + HEAD_Z + WALL])
            cube([S3_BOX_W - 2*WALL, S3_BOX_D - 2*WALL, S3_BOX_H]);

        // Furo da lente da camera OV2640 apontando para baixo (centro do berco QR)
        translate([QR_CENTER_X + LENS_OFFSET_X, QR_CENTER_Y, BASE_H + HEAD_Z - 1])
            cylinder(h=WALL + 2, d=LENS_DIA);

        // Slots de ventilacao lateral no alojamento da S3 (5 aberturas)
        for (i = [0:4])
            translate([QR_CENTER_X - 20 + i*9, QR_CENTER_Y - S3_BOX_D/2 - 0.5, BASE_H + HEAD_Z + 11])
                cube([4, S3_BOX_D + 1.0, 9]);

        // Fenda lateral esquerda USB-C (12x8 mm) para gravacao/debug sem desmontar
        translate([QR_CENTER_X - S3_BOX_W/2 - 0.5, QR_CENTER_Y - 6.0, BASE_H + HEAD_Z + 7.0])
            cube([WALL + 1.0, 12.0, 8.0]);

        // Gravacao externa discreta no mastro: "T4:C09/C10" e na caixa S3: "USB"
        translate([ARM_BASE_X + ARM_W - 0.35, ARM_BASE_Y + ARM_D/2, BASE_H + 45])
            rotate([90, 0, 90]) label_text("T4:C09/C10", 3.2, 0.5);
        translate([QR_CENTER_X - S3_BOX_W/2 + 0.35, QR_CENTER_Y, BASE_H + HEAD_Z + 20.5])
            rotate([90, 0, -90]) label_text("USB", 2.8, 0.5);

        // 4 furos M3 externos do flange (X=146/162, Y=28/68 — acessiveis por cima!)
        for (px = [ARM_BASE_X + 4, ARM_BASE_X + ARM_W - 4], py = [ARM_BASE_Y - 6, ARM_BASE_Y + ARM_D + 6])
            translate([px, py, BASE_H - 0.5])
                cylinder(h=6, d=3.4);
    }
}

module peca_tampa() {
    translate([WALL + 0.5, BASE_D - WALL, WALL + 0.5]) {
        difference() {
            cube([BASE_W - 2*WALL - 1.0, WALL, BASE_H - 2*WALL - 1.0]);
            // Furo entrada P4 12V (ou 9V) — Ø12.0 mm (cabos C01/C03)
            translate([24, -0.5, 21]) rotate([-90, 0, 0]) cylinder(h=WALL + 1.0, d=12.0);
            // Recorte chave gangorra KCD1 (isolacao 6xAA: 19.5x13.0 mm, cabos C04/C05)
            translate([46, -0.5, 14.5]) cube([19.5, WALL + 1.0, 13.0]);
            // 5 frestas de ventilacao (4x24 mm, passo 10 mm)
            for (i = [0:4])
                translate([90 + i*10, -0.5, 10.5]) cube([4, WALL + 1.0, 24]);
            // 4 furos M3 nos cantos (alinhados exatamente a X global 8/162, Z global 8/44)
            for (px = [4.5, BASE_W - 2*WALL - 5.5], pz = [4.5, BASE_H - 2*WALL - 5.5])
                translate([px, -0.5, pz]) rotate([-90, 0, 0]) cylinder(h=WALL + 1.0, d=3.4);

            // Gravacoes externas em baixo-relevo (0.5 mm) na face traseira (Y=WALL)
            translate([24, WALL - 0.35, 33.5]) rotate([90, 0, 180]) label_text("12V P4", 3.6, 0.6);
            translate([24, WALL - 0.35, 9.0])  rotate([90, 0, 180]) label_text("C01/C03", 2.6, 0.6);
            translate([55.75, WALL - 0.35, 33.5]) rotate([90, 0, 180]) label_text("BAT 6xAA", 3.4, 0.6);
            translate([55.75, WALL - 0.35, 9.0])  rotate([90, 0, 180]) label_text("C04/C05", 2.6, 0.6);
            translate([112, WALL - 0.35, 39.0]) rotate([90, 0, 180]) label_text("VENT", 3.0, 0.6);
        }
    }
}

// ============================================================================
if (part == "base")    peca_base();
if (part == "frontal") peca_frontal();
if (part == "braco")   peca_braco();
if (part == "tampa")   peca_tampa();
if (part == "montado") {
    color("#334155") peca_base();
    color("#1e40af") peca_frontal();
    color("#0f766e") peca_braco();
    color("#475569") peca_tampa();
}
