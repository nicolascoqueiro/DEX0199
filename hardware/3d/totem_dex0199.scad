// ============================================================================
// DEX0199 - Gabinete Totem de Bancada (PROTOTIPO DE TESTE v0.1)
// Todas as medidas estao em milimetros (mm).
// ATENCAO: Como este e um prototipo de teste, confira as dimensoes reais
// do seu lote de placas com um paquimetro antes da impressao definitiva!
//
// Peca selecionada para exportar STL no OpenSCAD:
//   "montado" -> visao geral montada (nao imprimir junto)
//   "base"    -> Peca 01: Base + Berco QR + Baia Pilhas/Buck/RTC
//   "frontal" -> Peca 02: Painel Inclinado 35° (CYD 2.8" + NFC PN532)
//   "braco"   -> Peca 03: Braco Elevado da Camera ESP32-S3 (145 mm)
//   "tampa"   -> Peca 04: Tampa Traseira Removivel + Cortes Energia
// ============================================================================

part = "montado"; // [montado, base, frontal, braco, tampa]
$fn = 32;

// --- Parametros Gerais (mm) ---
BASE_W = 170.0;      // Largura total (X)
BASE_D = 175.0;      // Profundidade total (Y)
BASE_H = 46.0;       // Altura da base (Z)
WALL   = 3.0;        // Espessura padrao das paredes

// --- Berco QR (frente da base) ---
QR_PAD_W = 90.0;     // Area util fosca para apoiar etiquetas/itens
QR_PAD_D = 90.0;
QR_CENTER_X = 76.0;  // Deslocado ligeiramente para esquerda para dar espaco ao mastro a direita
QR_CENTER_Y = 48.0;
QR_RIM_H = 3.0;      // Batente de alinhamento

// --- Baias Internas da Base ---
BAT_W = 66.0;  BAT_D = 60.0;  BAT_H = 18.0;  // Suporte 4x pilhas AA
PWR_W = 44.0;  PWR_D = 34.0;                 // Placa Buck MP1584EN + 2x SS34 + Cap 1000uF
RTC_W = 40.0;  RTC_D = 24.0;                 // Modulo DS3231 (ZS-042)

// --- Painel Frontal Inclinado (CYD + PN532) ---
// Angulo negativo (-35°) inclina o topo para tras (+Y), deixando a tela voltada para cima/usuario
PANEL_ANG = -35.0;   // Inclinacao ergonomica em graus
PANEL_W   = 164.0;
PANEL_H   = 76.0;
PANEL_D   = 26.0;

// CYD (ESP32-2432S028) - lado esquerdo do painel
CYD_PCB_W = 88.0;    CYD_PCB_H = 52.0;       // 86x50 + folga
CYD_WIN_W = 60.0;    CYD_WIN_H = 45.0;       // Janela visivel LCD 2.8"
CYD_HOLE_DX = 80.0;  CYD_HOLE_DY = 44.0;     // Entre centros M3

// PN532 V3 Red (NFC) - lado direito do painel (parede frontal fina de PLA)
NFC_PCB_W = 44.5;    NFC_PCB_H = 42.0;       // 42.7x40.4 + folga
NFC_WALL  = 1.6;     // Parede fina de PLA na frente da antena (nao usar metal!)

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

module peca_base() {
    difference() {
        union() {
            // Casco principal da base (aberto atras para a tampa)
            difference() {
                cube([BASE_W, BASE_D, BASE_H]);
                // Cavidade interna (deixa piso=WALL, frente/laterais=WALL, teto sob berco=WALL)
                translate([WALL, WALL, WALL])
                    cube([BASE_W - 2*WALL, BASE_D - WALL + 0.5, BASE_H - 2*WALL]);
                // Abertura superior traseira (Y: 96..172) para fiação e encaixe do painel frontal
                translate([WALL + 6, 98, BASE_H - WALL - 0.5])
                    cube([BASE_W - 2*WALL - 12, BASE_D - 104, WALL + 1.5]);
            }

            // Batente elevado ao redor do Berco QR (90x90 mm centrado em QR_CENTER)
            difference() {
                translate([QR_CENTER_X - QR_PAD_W/2 - 3, QR_CENTER_Y - QR_PAD_D/2 - 3, BASE_H])
                    cube([QR_PAD_W + 6, QR_PAD_D + 6, QR_RIM_H]);
                translate([QR_CENTER_X - QR_PAD_W/2, QR_CENTER_Y - QR_PAD_D/2, BASE_H - 0.5])
                    cube([QR_PAD_W, QR_PAD_D, QR_RIM_H + 1.0]);
            }

            // Guias internas da baia de 4x pilhas AA (esquerda traseira)
            translate([8, 102, WALL]) {
                cube([BAT_W + 4, 2, 10]);
                translate([0, BAT_D + 2, 0]) cube([BAT_W + 4, 2, 10]);
                cube([2, BAT_D + 4, 10]);
                translate([BAT_W + 2, 0, 0]) cube([2, BAT_D + 4, 10]);
            }

            // Suportes M3 para placa de energia (Buck + SS34 + Cap)
            for (dx = [0, PWR_W - 6], dy = [0, PWR_D - 6])
                translate([84 + dx, 105 + dy, WALL]) m3_boss(6, od=6.0, id=2.4);

            // Guias para modulo RTC DS3231 (proximo a tampa para troca da CR2032)
            translate([82, 144, WALL]) {
                cube([RTC_W + 4, 2, 6]);
                translate([0, RTC_D + 2, 0]) cube([RTC_W + 4, 2, 6]);
            }

            // Base reforcada para aparafusar o braco da camera (lado direito)
            translate([ARM_BASE_X - 2, ARM_BASE_Y - 2, BASE_H - 6])
                cube([ARM_W + 4, ARM_D + 4, 6]);

            // Torres M3 para fixar a tampa traseira
            for (px = [8, BASE_W - 8], py = [BASE_D - 6])
                for (pz = [8, BASE_H - 8])
                    translate([px, py, pz]) rotate([-90, 0, 0]) m3_boss(6, od=7.0, id=2.6);
        }

        // Passa-cabo interno do braco da camera para dentro da base
        translate([ARM_BASE_X + 7, ARM_BASE_Y + 9, BASE_H - 12])
            cube([10, 10, 14]);

        // 4 furos M3 para fixacao do braco da camera
        for (dx = [4, ARM_W - 4], dy = [4, ARM_D - 4])
            translate([ARM_BASE_X + dx, ARM_BASE_Y + dy, BASE_H - 10])
                cylinder(h=12, d=3.2);

        // Furos M3 de fixacao do painel frontal na mesa superior (Y=96..170)
        for (px = [14, BASE_W - 14], py = [104, 162])
            translate([px, py, BASE_H - 8]) cylinder(h=10, d=3.2);
    }
}

module peca_frontal() {
    // Caixa inclinada com berco da CYD (esquerda) e PN532 NFC (direita)
    translate([3, 96, BASE_H]) {
        // Flange inferior para parafusar na base
        difference() {
            cube([PANEL_W, 70, WALL]);
            translate([10, 8, -0.5]) cube([PANEL_W - 20, 54, WALL + 1.0]);
            for (px = [11, PANEL_W - 11], py = [8, 62])
                translate([px, py, -0.5]) cylinder(h=WALL + 1.0, d=3.4);
        }

        // Corpo inclinado em 35 graus
        translate([0, 0, WALL])
        rotate([PANEL_ANG, 0, 0]) {
            difference() {
                cube([PANEL_W, PANEL_D, PANEL_H]);
                // Cavidade traseira para placas e fios (mantem frente=NFC_WALL na zona NFC)
                translate([WALL, WALL, WALL])
                    cube([PANEL_W - 2*WALL, PANEL_D - WALL + 1.0, PANEL_H - 2*WALL]);

                // Janela da tela TFT 2.8" (CYD a esquerda)
                translate([10 + (CYD_PCB_W - CYD_WIN_W)/2, -0.5, 12 + (CYD_PCB_H - CYD_WIN_H)/2])
                    cube([CYD_WIN_W, WALL + 1.5, CYD_WIN_H]);

                // Rebaixo interno para aliviar pressao na borda do touchscreen
                translate([10, WALL - 1.2, 12])
                    cube([CYD_PCB_W, 2.0, CYD_PCB_H]);

                // Rebaixo frontal fino (1.6 mm) na area da antena PN532 (direita)
                translate([106, -0.5, 16])
                    cube([NFC_PCB_W, WALL - NFC_WALL + 0.5, NFC_PCB_H]);
            }

            // 4 torres M3 para fixar a placa CYD por dentro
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
            // Furo entrada P4 5V / USB-C
            translate([24, -0.5, 18]) rotate([-90, 0, 0]) cylinder(h=WALL + 1.0, d=12.0);
            // Recorte chave gangorra KCD1 (isolacao das pilhas)
            translate([46, -0.5, 12]) cube([19.5, WALL + 1.0, 13.0]);
            // Frestas de ventilacao
            for (i = [0:4])
                translate([90 + i*10, -0.5, 10]) cube([4, WALL + 1.0, 20]);
            // Furos M3 nos cantos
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
