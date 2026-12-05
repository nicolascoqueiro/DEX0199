// ============================================================================
// DEX0199 - Gabinete Totem de Bancada (PROTOTIPO DE TESTE v0.2)
// Todas as medidas estao em milimetros (mm).
// ATENCAO: Confira as dimensoes reais do seu lote de placas com um paquimetro
// antes da impressao definitiva!
//
// Novidades da v0.2 (baixo custo):
//   + Base elevada para 52 mm (acomoda 6x pilhas AA empilhadas 3x2 + caps)
//   + Baia de energia ampliada (54x38 mm) p/ OR-ing 2xSS34 + Fusivel 2A +
//     Cap 1000uF + Buck MP1584EN (5.0V fixos) + Cap 470uF/100nF + borne
//   + Suporte de caneta stylus CYD (tipo loteria/banco) na aba esquerda:
//     coldre tubular Ø10 mm + dreno Ø3 mm + olhal Ø5 mm p/ cordao espiral
//   + Recorte de dedo (32 mm) na borda frontal do berco QR p/ tirar cartoes
//   + 4 rebaixos inferiores Ø14x1.5 mm p/ pes antiderrapantes (silicone/EVA)
//   + 2 alcas internas p/ abracadeira nylon (alivio de tensao dos cabos)
//   + Furo LED 5 mm no painel frontal (indica energia da tomada vs pilhas)
//   + Fenda USB-C (12x8 mm) no alojamento da ESP32-S3 p/ gravacao/debug
//   + Corrigido desalinhamento de 4 mm nos furos traseiros M3 do painel (Y=158)
//   + Recorte inferior do painel inclinado em Z=BASE_H (nao invade as pilhas)
//
// Peca selecionada para exportar STL no OpenSCAD:
//   "montado" -> visao geral montada (nao imprimir junto)
//   "base"    -> Peca 01: Base + Berco QR + Porta-caneta + Baias internas
//   "frontal" -> Peca 02: Painel Inclinado 35° (CYD 2.8" + NFC PN532 + LED)
//   "braco"   -> Peca 03: Braco Elevado da Camera ESP32-S3 (foco 145 mm)
//   "tampa"   -> Peca 04: Tampa Traseira Removivel + Cortes Energia
// ============================================================================

part = "montado"; // [montado, base, frontal, braco, tampa]
$fn = 36;

// --- Parametros Gerais (mm) ---
BASE_W = 170.0;      // Largura total (X)
BASE_D = 175.0;      // Profundidade total (Y)
BASE_H = 52.0;       // Altura da base (Z) - comporta 6xAA 3x2 (29 mm) + folga
WALL   = 3.0;        // Espessura padrao das paredes

// --- Berco QR (frente da base) ---
QR_PAD_W    = 90.0;  // Area util fosca para apoiar etiquetas/itens
QR_PAD_D    = 90.0;
QR_CENTER_X = 76.0;  // Deslocado para esquerda (espaco do mastro a direita)
QR_CENTER_Y = 48.0;
QR_RIM_H    = 3.0;   // Batente de alinhamento
QR_NOTCH_W  = 32.0;  // Recorte frontal de dedo para retirar cartoes finos

// --- Suporte Caneta Stylus CYD (tipo loteria - aba esquerda) ---
PEN_X       = 15.0;  // Centro X do coldre (aba esquerda X=3..28)
PEN_Y       = 34.0;  // Centro Y do coldre
PEN_ID      = 10.0;  // Diametro interno (stylus CYD ~6 mm, cabe ate 9 mm)
PEN_OD      = 16.0;  // Diametro externo (parede 3 mm)
PEN_DEPTH_IN = 26.0; // Profundidade embutida abaixo da mesa
PEN_COLLAR_H = 12.0; // Altura do colarinho acima da mesa (total util ~38 mm)
TETHER_Y    = 60.0;  // Centro Y do olhal anti-perda (cordao espiral ~35 cm)
TETHER_HOLE = 5.0;   // Furo passante para argola/cordao/corrente bolinha

// --- Pes Antiderrapantes (rebaixos no fundo p/ silicone/EVA) ---
FOOT_DIA    = 14.0;
FOOT_DEPTH  = 1.5;

// --- Baias Internas da Base ---
// Suporte 6xAA empilhado 3x2 (~58x48x29 mm) OU 4xAA (~63x58x16 mm)
BAT_W = 66.0;  BAT_D = 60.0;  BAT_H = 32.0;
// Placa Energia v0.2: 2x SS34 + Fusivel 2A + Cap 1000uF + Buck MP1584EN (5V) + Cap 470uF + borne
PWR_W = 54.0;  PWR_D = 38.0;
// Modulo RTC DS3231 (ZS-042 + pilha CR2032)
RTC_W = 40.0;  RTC_D = 24.0;

// --- Painel Frontal Inclinado (CYD + PN532 + LED Energia) ---
// Angulo negativo (-35°) inclina o topo para tras (+Y), voltando a tela ao usuario
PANEL_ANG = -35.0;   // Inclinacao ergonomica em graus
PANEL_W   = 164.0;
PANEL_H   = 76.0;
PANEL_D   = 26.0;

// CYD (ESP32-2432S028) - lado esquerdo do painel
CYD_PCB_W   = 88.0;  CYD_PCB_H   = 52.0;  // 86x50 + folga
CYD_WIN_W   = 60.0;  CYD_WIN_H   = 45.0;  // Janela visivel LCD 2.8"
CYD_HOLE_DX = 80.0;  CYD_HOLE_DY = 44.0;  // Entre centros M3

// PN532 V3 Red (NFC) - lado direito do painel (parede frontal fina de PLA)
NFC_PCB_W = 44.5;    NFC_PCB_H = 42.0;    // 42.7x40.4 + folga
NFC_WALL  = 1.6;     // Parede fina de PLA na frente da antena (nao usar metal!)

// LED indicador de energia da tomada (verde 5 mm + resistor 1k antes de D1)
LED_DIA = 5.2;

// --- Braco da Camera ESP32-S3 ---
CAM_HEIGHT_ABOVE_PAD = 145.0; // Distancia focal nominal ate o berco QR
ARM_BASE_X = 142.0;
ARM_BASE_Y = 34.0;
ARM_W = 24.0;
ARM_D = 28.0;
S3_BOX_W = 46.0;     S3_BOX_D = 32.0;  S3_BOX_H = 24.0;
LENS_DIA = 10.0;

// ============================================================================
module m3_boss(h, od=7.0, id=2.8) {
    difference() {
        cylinder(h=h, d=od);
        translate([0, 0, -0.5]) cylinder(h=h+1.0, d=id);
    }
}

module ziptie_anchor() {
    // Alca interna impressa para abracadeira nylon (alivio de tensao dos cabos)
    difference() {
        cube([10.0, 6.0, 6.5], center=false);
        translate([2.5, -0.5, 0.0]) cube([5.0, 7.0, 3.5]);
    }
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
                // Abertura superior traseira (Y: 98..169) para fiacao e encaixe do painel
                translate([WALL + 6, 98, BASE_H - WALL - 0.5])
                    cube([BASE_W - 2*WALL - 12, BASE_D - 104, WALL + 1.5]);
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

            // Guias internas da baia de pilhas (6xAA empilhado 3x2 ou 4xAA)
            translate([8, 102, WALL]) {
                cube([BAT_W + 4, 2, 12]);
                translate([0, BAT_D + 2, 0]) cube([BAT_W + 4, 2, 12]);
                cube([2, BAT_D + 4, 12]);
                translate([BAT_W + 2, 0, 0]) cube([2, BAT_D + 4, 12]);
            }

            // 4 suportes M3 para placa de energia v0.2 (54x38 mm -> entre centros 48x32)
            for (dx = [0, PWR_W - 6], dy = [0, PWR_D - 6])
                translate([84 + dx, 103 + dy, WALL]) m3_boss(6, od=6.0, id=2.4);

            // Guias para modulo RTC DS3231 (proximo a tampa para troca da CR2032)
            translate([82, 144, WALL]) {
                cube([RTC_W + 4, 2, 6]);
                translate([0, RTC_D + 2, 0]) cube([RTC_W + 4, 2, 6]);
            }

            // 2 alcas internas para abracadeira nylon (alivio de tensao dos cabos)
            translate([138, 158, WALL]) ziptie_anchor();
            translate([144, 88, WALL])  ziptie_anchor();

            // Base reforcada para aparafusar o braco da camera (lado direito)
            translate([ARM_BASE_X - 2, ARM_BASE_Y - 2, BASE_H - 6])
                cube([ARM_W + 4, ARM_D + 4, 6]);

            // 4 torres M3 para fixar a tampa traseira
            for (px = [8, BASE_W - 8], py = [BASE_D - 6])
                for (pz = [8, BASE_H - 8])
                    translate([px, py, pz]) rotate([-90, 0, 0]) m3_boss(6, od=7.0, id=2.6);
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

        // 4 furos M3 para fixacao do braco da camera (16x20 mm entre centros)
        for (dx = [4, ARM_W - 4], dy = [4, ARM_D - 4])
            translate([ARM_BASE_X + dx, ARM_BASE_Y + dy, BASE_H - 10])
                cylinder(h=12, d=3.2);

        // 4 furos M3 de fixacao do painel frontal (ALINHADOS com o flange: Y=104 e Y=158!)
        for (px = [14, BASE_W - 14], py = [104, 158])
            translate([px, py, BASE_H - 8]) cylinder(h=10, d=3.2);

        // 4 rebaixos inferiores p/ pes antiderrapantes (silicone/EVA Ø14x1.5 mm)
        for (fx = [18, BASE_W - 18], fy = [18, BASE_D - 18])
            translate([fx, fy, -0.2]) cylinder(h=FOOT_DEPTH + 0.2, d=FOOT_DIA);
    }
}

module peca_frontal() {
    // Caixa inclinada 35° com berco CYD (esq), PN532 NFC (dir) e LED energia
    translate([3, 96, BASE_H]) {
        // Flange inferior para parafusar na base (Y global: 96..166)
        difference() {
            cube([PANEL_W, 70, WALL]);
            translate([10, 8, -0.5]) cube([PANEL_W - 20, 54, WALL + 1.0]);
            // Furos M3 em X global 14, 156 | Y global 104, 158
            for (px = [11, PANEL_W - 11], py = [8, 62])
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

                    // Furo LED 5 mm indicador de tomada (acima da zona NFC, sem firmware)
                    translate([128.25, -0.5, 66.5])
                        rotate([-90, 0, 0]) cylinder(h=WALL + 1.5, d=LED_DIA);
                }

                // 4 torres M3 para fixar a placa CYD por dentro (80x44 mm entre centros)
                for (dx = [0, CYD_HOLE_DX], dy = [0, CYD_HOLE_DY])
                    translate([14 + dx, WALL, 16 + dy])
                        rotate([-90, 0, 0]) m3_boss(5.0, od=6.0, id=2.6);

                // Guias para encaixe do PN532 V3 (sem parafusos metalicos perto da antena)
                translate([105, WALL, 15]) {
                    cube([NFC_PCB_W + 2, 6, 2]);
                    translate([0, 0, NFC_PCB_H + 1]) cube([NFC_PCB_W + 2, 6, 2]);
                }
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
            // Flange de fixacao na base
            translate([ARM_BASE_X - 4, ARM_BASE_Y - 4, BASE_H])
                cube([ARM_W + 8, ARM_D + 8, 4]);

            // Coluna vertical
            translate([ARM_BASE_X, ARM_BASE_Y, BASE_H])
                cube([ARM_W, ARM_D, MAST_H + 16]);

            // Braco horizontal ate o centro do berco QR
            translate([QR_CENTER_X - S3_BOX_W/2, ARM_BASE_Y, BASE_H + HEAD_Z])
                cube([SPAN_X + S3_BOX_W/2 + ARM_W/2, ARM_D, 16]);

            // Alojamento superior da ESP32-S3 + Camera
            translate([QR_CENTER_X - S3_BOX_W/2, QR_CENTER_Y - S3_BOX_D/2, BASE_H + HEAD_Z])
                cube([S3_BOX_W, S3_BOX_D, S3_BOX_H]);
        }

        // Canaleta interna de energia (5V/GND) descendo pelo mastro ate a base
        translate([ARM_BASE_X + 7, ARM_BASE_Y + 9, BASE_H - 0.5])
            cube([10, 10, MAST_H + 12]);
        translate([QR_CENTER_X, ARM_BASE_Y + 9, BASE_H + HEAD_Z + 4])
            cube([SPAN_X + 10, 10, 8]);

        // Cavidade interna da ESP32-S3
        translate([QR_CENTER_X - S3_BOX_W/2 + WALL, QR_CENTER_Y - S3_BOX_D/2 + WALL, BASE_H + HEAD_Z + WALL])
            cube([S3_BOX_W - 2*WALL, S3_BOX_D - 2*WALL, S3_BOX_H]);

        // Furo da lente da camera OV2640 apontando para baixo (centro do berco QR)
        translate([QR_CENTER_X, QR_CENTER_Y, BASE_H + HEAD_Z - 1])
            cylinder(h=WALL + 2, d=LENS_DIA);

        // Slots de ventilacao lateral no alojamento da S3
        for (i = [0:3])
            translate([QR_CENTER_X - 14 + i*9, QR_CENTER_Y - S3_BOX_D/2 - 0.5, BASE_H + HEAD_Z + 10])
                cube([4, S3_BOX_D + 1.0, 8]);

        // Fenda lateral esquerda USB-C (12x8 mm) para gravacao/debug sem desmontar
        translate([QR_CENTER_X - S3_BOX_W/2 - 0.5, QR_CENTER_Y - 6.0, BASE_H + HEAD_Z + 7.0])
            cube([WALL + 1.0, 12.0, 8.0]);

        // Furos M3 do flange
        for (dx = [4, ARM_W - 4], dy = [4, ARM_D - 4])
            translate([ARM_BASE_X + dx, ARM_BASE_Y + dy, BASE_H - 0.5])
                cylinder(h=6, d=3.4);
    }
}

module peca_tampa() {
    translate([WALL + 0.5, BASE_D - WALL, WALL + 0.5]) {
        difference() {
            cube([BASE_W - 2*WALL - 1.0, WALL, BASE_H - 2*WALL - 1.0]);
            // Furo entrada P4 12V (ou 9V) — Ø12.0 mm
            translate([24, -0.5, 21]) rotate([-90, 0, 0]) cylinder(h=WALL + 1.0, d=12.0);
            // Recorte chave gangorra KCD1 (isolacao das pilhas 6xAA: 19.5x13.0 mm)
            translate([46, -0.5, 14.5]) cube([19.5, WALL + 1.0, 13.0]);
            // 5 frestas de ventilacao (4x24 mm, passo 10 mm)
            for (i = [0:4])
                translate([90 + i*10, -0.5, 10.5]) cube([4, WALL + 1.0, 24]);
            // 4 furos M3 nos cantos
            for (px = [5, BASE_W - 2*WALL - 6], pz = [5, BASE_H - 2*WALL - 6])
                translate([px, -0.5, pz]) rotate([-90, 0, 0]) cylinder(h=WALL + 1.0, d=3.4);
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
