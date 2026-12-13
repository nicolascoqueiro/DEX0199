#!/usr/bin/env python3
"""Gerador Parametrico 3D v2.0 (Manifold B-Rep em Python Puro) do Totem DEX0199.

Gera (100% stdlib, zero dependencias externas):
  * hardware/3d/stl/01_base_e_berco_qr.stl
  * hardware/3d/stl/02_painel_frontal_cyd_nfc.stl
  * hardware/3d/stl/03_braco_camera_s3.stl
  * hardware/3d/stl/04_pedestal_mastro.stl
  * hardware/3d/stl/05_tampa_inferior.stl
  * hardware/3d/stl/06_tampa_painel.stl
  * hardware/3d/stl/07_tampa_s3.stl
  * hardware/3d/stl/totem_completo_montado.stl
  * docs/hardware/img/desenho_tecnico_3d.svg
"""

import glob
import math
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
DIR_STL = os.path.join(AQUI, "stl")
PATH_SVG = os.path.join(RAIZ, "docs", "hardware", "img", "desenho_tecnico_3d.svg")

if AQUI not in sys.path:
    sys.path.insert(0, AQUI)

import dimensoes_v2 as D
from cad_kernel import (
    ConformalGrid,
    ManifoldMesh,
    add_tube_between_rings,
    circle_ring_2d,
)


# ===========================================================================
# PECA 01: BASE + BERCO QR ABERTO + BAIAS INTERNAS + PRENSA-CABO (0% SUPORTES)
# ===========================================================================

def construir_base():
    """Imprime DE CABECA PARA BAIXO (Z=28 na mesa PEI -> fosco anti-reflexo, 0% suportes)."""
    g = ConformalGrid("01_base_e_berco_qr")
    z0, z1 = D.BASE_Z0, D.BASE_H  # 3.0 .. 28.0
    z_in = D.BASE_H - D.BASE_TOP_T  # 25.0

    # Casco principal aberto por baixo
    g.add_box(0.0, D.BASE_W, 0.0, D.BASE_D, z0, z1)
    g.sub_box(D.WALL, D.BASE_W - D.WALL, D.WALL, D.BASE_D - D.WALL, z0, z_in)

    # 4 torres internas de fixacao da tampa inferior (com rasgo de porca M3 cativa!)
    for bx, by in D.BASE_COVER_HOLES:
        x0 = max(D.WALL, bx - 5.0)
        x1 = min(D.BASE_W - D.WALL, bx + 5.0)
        y0 = max(D.WALL, by - 5.0)
        y1 = min(D.BASE_D - D.WALL, by + 5.0)
        g.add_box(x0, x1, y0, y1, z0, z_in)
        # Furo passante M3 vindo de baixo (Z = 3 .. 14)
        g.sub_oct_hole_z(bx, by, D.M3_CLEAR_D, z0, 14.0)
        # Alojamento lateral de porca M3 cativa (5.6 x 2.8 mm em Z = 9.0 .. 11.8)
        nh = D.M3_NUT_AF / 2.0
        if by < D.BASE_D / 2.0:
            # Abre para +Y (centro da base)
            g.sub_box(bx - nh, bx + nh, by - nh, y1, 9.0, 9.0 + D.M3_NUT_H)
        else:
            # Abre para -Y (centro da base)
            g.sub_box(bx - nh, bx + nh, y0, by + nh, 9.0, 9.0 + D.M3_NUT_H)

    # Divisoria rasa entre Baia de Lastro (frente) e Baia de Energia 5V/Mini-UPS (tras)
    g.add_box(D.WALL, D.BASE_W - D.WALL, 65.0, 67.5, 17.0, z_in)
    # Recorte de passagem de fios na divisoria (lado esquerdo sob o painel/mastro)
    g.sub_box(16.0, 44.0, 65.0, 67.5, 17.0, z_in)

    # Recorte traseiro para cabo/conector USB-C 5V (aberto em Z=3 -> 0 suportes invertido!)
    g.sub_box(D.PWR_CABLE_X0, D.PWR_CABLE_X1, D.BASE_D - D.WALL, D.BASE_D, D.PWR_CABLE_Z0, D.PWR_CABLE_Z1)

    # Labirinto prensa-cabo em S (alivio de tracao, cresce do teto Z=25 ate Z=6 -> 0 suportes!)
    g.add_box(100.0, 104.0, 154.0, 158.0, 6.0, z_in)
    g.add_box(108.0, 112.0, 147.0, 151.0, 6.0, z_in)
    g.add_box(116.0, 120.0, 154.0, 158.0, 6.0, z_in)

    # Guias em L rebaixadas 0.8 mm no Berco QR (Z=27.2..28.0) -> topo fica 100% plano na mesa!
    gx0 = D.QR_CX - D.QR_TARGET / 2.0  # 29.0
    gx1 = D.QR_CX + D.QR_TARGET / 2.0  # 87.0
    gy0 = D.QR_CY - D.QR_TARGET / 2.0  # 4.0
    gy1 = D.QR_CY + D.QR_TARGET / 2.0  # 62.0
    g.sub_box(gx0, gx1 + D.QR_GROOVE_W, gy1, gy1 + D.QR_GROOVE_W, z1 - D.QR_GROOVE_D, z1)  # fundo do L
    g.sub_box(gx1, gx1 + D.QR_GROOVE_W, gy0, gy1 + D.QR_GROOVE_W, z1 - D.QR_GROOVE_D, z1)  # direita do L

    # Passa-cabo vertical sob o Mastro Traseiro-Esquerdo (16 x 16 mm >= O16 mm)
    g.sub_box(D.MAST_CABLE_X0, D.MAST_CABLE_X1, D.MAST_CABLE_Y0, D.MAST_CABLE_Y1, z_in, z1)

    # Passagem de cabos Base <-> Painel Frontal (20 x 16 mm sob CYD P1/P3)
    g.sub_box(D.PANEL_CABLE_X0, D.PANEL_CABLE_X1, D.PANEL_CABLE_Y0, D.PANEL_CABLE_Y1, z_in, z1)

    # 4 furos M3 para fixacao do Painel Frontal
    for px, py in D.PANEL_MOUNT_HOLES:
        g.sub_oct_hole_z(px, py, D.M3_CLEAR_D, z_in, z1)

    # 4 furos M3 para fixacao do Pedestal do Mastro Traseiro-Esquerdo
    for mx, my in D.MAST_MOUNT_HOLES:
        g.sub_oct_hole_z(mx, my, D.M3_CLEAR_D, z_in, z1)

    return g.build()


# ===========================================================================
# PECA 02: PAINEL FRONTAL 35 deg (CUNHA FECHADA, BASE PLANA EM Z = 28.000 mm!)
# ===========================================================================

def _add_blind_cyl_boss_on_plane(mesh, origin, u_ax, v_ax, w_ax, u0, u1, v0, v1,
                                 w_base, w_top, hole_dia, hole_depth, n_sides=12):
    """Extruda uma torre quadrada com furo circular cego em +w (onde u x v = -w!)."""
    def pt(u, v, w):
        return (
            origin[0] + u * u_ax[0] + v * v_ax[0] + w * w_ax[0],
            origin[1] + u * u_ax[1] + v * v_ax[1] + w * w_ax[1],
            origin[2] + u * u_ax[2] + v * v_ax[2] + w * w_ax[2],
        )

    # Como u x v = -w (sistema mao esquerda em u,v,w), a ordem CCW vista de +w e reversa em (u,v)!
    # 4 paredes externas da torre (normais p/ fora da torre)
    corners = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    for i in range(4):
        a = corners[i]
        b = corners[(i + 1) % 4]
        # (b - a) x (+w): em (u,v) CCW, (b-a) gira +90 deg -> em u x v = -w, (b-a) x (+w) aponta p/ DENTRO!
        # Logo (+w) x (b-a) aponta p/ FORA! -> [a_base, a_top, b_top, b_base]
        mesh.add_poly([pt(a[0], a[1], w_base), pt(a[0], a[1], w_top),
                       pt(b[0], b[1], w_top), pt(b[0], b[1], w_base)])

    # Topo da torre com furo circular (normal +w = -(u x v) -> flip=True!)
    uc = 0.5 * (u0 + u1)
    vc = 0.5 * (v0 + v1)
    ring_ccw = circle_ring_2d(uc, vc, hole_dia, n_sides=n_sides, ccw=True)
    ring_cw = list(reversed(ring_ccw))
    top_origin = pt(0.0, 0.0, w_top)
    mesh.add_planar_face_with_holes(top_origin, u_ax, v_ax, corners, [ring_cw], flip=True)

    # Parede interna do furo cego (w_top -> w_floor): com flip=True, borda do furo no topo
    # percorre ring_ccw; logo a parede do tubo deve percorrer ring_cw no topo!
    w_floor = w_top - hole_depth
    ring_top_cw = [pt(u, v, w_top) for u, v in ring_cw]
    ring_bot_cw = [pt(u, v, w_floor) for u, v in ring_cw]
    add_tube_between_rings(mesh, ring_bot_cw, ring_top_cw, inward=True)

    # Fundo do furo cego (normal +w -> ordem ring_cw!)
    mesh.add_poly(ring_bot_cw)


def _add_captive_nut_floor_boss(mesh, cx, cy, z_out, z_in, z_top, boss_half=4.5,
                                hole_d=D.M3_CLEAR_D, nut_af=D.M3_NUT_AF, nut_h=D.M3_NUT_H):
    """Torre M3 sobre o piso do painel (Z=28..31..37.5) com furo passante + porca cativa no topo!"""
    x0, x1 = cx - boss_half, cx + boss_half
    y0, y1 = cy - boss_half, cy + boss_half
    z_nut = z_top - nut_h
    nh = nut_af / 2.0

    # 4 paredes externas da torre (z_in -> z_top)
    sq_out = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for i in range(4):
        a, b = sq_out[i], sq_out[(i + 1) % 4]
        mesh.add_poly([(a[0], a[1], z_in), (b[0], b[1], z_in),
                       (b[0], b[1], z_top), (a[0], a[1], z_top)])

    # Topo da torre com alojamento quadrado de porca M3 cativa (5.6 x 5.6 mm)
    sq_nut_ccw = [(cx - nh, cy - nh), (cx + nh, cy - nh), (cx + nh, cy + nh), (cx - nh, cy + nh)]
    sq_nut_cw = list(reversed(sq_nut_ccw))
    mesh.add_planar_face_with_holes((0, 0, z_top), (1, 0, 0), (0, 1, 0), sq_out, [sq_nut_cw], flip=False)

    # 4 paredes internas do bolso da porca (z_nut -> z_top, normais p/ dentro)
    for i in range(4):
        a, b = sq_nut_ccw[i], sq_nut_ccw[(i + 1) % 4]
        mesh.add_poly([(a[0], a[1], z_nut), (a[0], a[1], z_top),
                       (b[0], b[1], z_top), (b[0], b[1], z_nut)])

    # Degrau de apoio da porca (z_nut: quadrado 5.6x5.6 menos circulo O3.4)
    ring_ccw = circle_ring_2d(cx, cy, hole_d, n_sides=12, ccw=True)
    ring_cw = list(reversed(ring_ccw))
    mesh.add_planar_face_with_holes((0, 0, z_nut), (1, 0, 0), (0, 1, 0), sq_nut_ccw, [ring_cw], flip=False)

    # Tubo do furo M3 de z_out (Z=28.0) ate z_nut
    add_tube_between_rings(
        mesh,
        [(x, y, z_out) for x, y in ring_ccw],
        [(x, y, z_nut) for x, y in ring_ccw],
        inward=True,
    )


def construir_painel():
    """Cunha fechada 35 deg: base 100% plana em Z=28.000, imprime de face p/ baixo (0% suportes)."""
    mesh = ManifoldMesh("02_painel_frontal_cyd_nfc")

    W = D.WALL
    X0, X1 = D.PANEL_X0, D.PANEL_X1           # 0 .. 160
    IX0, IX1 = X0 + W, X1 - W                 # 3 .. 157
    Y0, Y1 = D.PANEL_Y0, D.PANEL_Y1           # 66 .. 120
    Z0, Z1 = D.PANEL_Z0, D.PANEL_Z1           # 28 .. 84
    IZ0, IZ1 = Z0 + W, Z1 - W                 # 31 .. 81

    # Perfil externo Y-Z (CCW olhando de +X: P0->P1->P2->P3)
    P0 = (Y0, Z0)
    P1 = (Y1, Z0)
    P2 = (Y1, Z1)
    P3 = (D.PANEL_TOP_Y0, Z1)

    # Perfil interno Y-Z (w = 3.0 mm da face inclinada, Z=31, Z=81)
    v_Q0 = (W + W * D.PANEL_SIN) / D.PANEL_COS
    v_Q3 = (IZ1 - Z0 + W * D.PANEL_SIN) / D.PANEL_COS
    Q0 = (Y0 + v_Q0 * D.PANEL_SIN + W * D.PANEL_COS, IZ0)
    Q1 = (Y1, IZ0)
    Q2 = (Y1, IZ1)
    Q3 = (Y0 + v_Q3 * D.PANEL_SIN + W * D.PANEL_COS, IZ1)

    # Eixos locais da face frontal inclinada: ATENCAO u x v = (0, -cos35, +sin35) = -w (PARA FORA!)
    origin_f = (0.0, Y0, Z0)
    u_ax = (1.0, 0.0, 0.0)
    v_ax = (0.0, D.PANEL_SIN, D.PANEL_COS)
    w_ax = (0.0, D.PANEL_COS, -D.PANEL_SIN)

    def fpt(u, v, w):
        return (
            origin_f[0] + u * u_ax[0] + v * v_ax[0] + w * w_ax[0],
            origin_f[1] + u * u_ax[1] + v * v_ax[1] + w * w_ax[1],
            origin_f[2] + u * u_ax[2] + v * v_ax[2] + w * w_ax[2],
        )

    # ------------------------------------------------------------------
    # 1. FACE FRONTAL EXTERNA (w = 0, 100% LISA e COPLANAR, com janela CYD)
    # ------------------------------------------------------------------
    outer_f = [(X0, 0.0), (X1, 0.0), (X1, D.PANEL_SLANT_H), (X0, D.PANEL_SLANT_H)]
    win_ccw = [
        (D.CYD_WIN_U0, D.CYD_WIN_V0),
        (D.CYD_WIN_U1, D.CYD_WIN_V0),
        (D.CYD_WIN_U1, D.CYD_WIN_V1),
        (D.CYD_WIN_U0, D.CYD_WIN_V1),
    ]
    win_cw = list(reversed(win_ccw))
    # u x v = -w (PARA FORA!), logo flip=False aponta p/ fora!
    mesh.add_planar_face_with_holes(origin_f, u_ax, v_ax, outer_f, [win_cw], flip=False)

    # 4 paredes do tunel da janela CYD (w = 0 -> W, normais p/ dentro do furo)
    # No w=0 (flip=False), borda do furo percorre win_cw (b->a), logo tunel usa a->b em w=0!
    for i in range(4):
        a = win_ccw[i]
        b = win_ccw[(i + 1) % 4]
        mesh.add_poly([fpt(a[0], a[1], 0.0), fpt(b[0], b[1], 0.0),
                       fpt(b[0], b[1], W), fpt(a[0], a[1], W)])

    # ------------------------------------------------------------------
    # 2. FACE FRONTAL INTERNA (w = 3.0) + TORRES CYD + BOLSO NFC 1.2 mm
    # ------------------------------------------------------------------
    inner_f = [(IX0, v_Q0), (IX1, v_Q0), (IX1, v_Q3), (IX0, v_Q3)]
    holes_inner_f = [win_cw]

    # 4 bases das torres M3 da CYD (78.0 x 42.0 mm exatos!)
    sh = D.CYD_STANDOFF_W / 2.0
    for cu, cv in D.CYD_HOLES_UV:
        u0, u1 = cu - sh, cu + sh
        v0, v1 = cv - sh, cv + sh
        holes_inner_f.append([(u0, v0), (u0, v1), (u1, v1), (u1, v0)])  # CW
        _add_blind_cyl_boss_on_plane(
            mesh, origin_f, u_ax, v_ax, w_ax,
            u0, u1, v0, v1,
            w_base=W, w_top=W + D.CYD_STANDOFF_H,
            hole_dia=D.M3_TAP_D, hole_depth=3.7, n_sides=12,
        )

    # Bolso interno PN532 (parede frontal lisa de 1.2 mm!) + guias plasticas (w=1.2..7.2)
    nu0, nu1 = D.NFC_U0, D.NFC_U1               # 111.6 .. 155.0
    nv0, nv1 = D.NFC_V0, D.NFC_V1               # 14.9 .. 56.1
    ru0, ru1 = nu0 - 2.0, nu1 + 1.5             # 109.6 .. 156.5 (< 157!)
    rv0, rv1 = nv0 - 2.0, nv1 + 2.0             # 12.9 .. 58.1
    nfc_out_ccw = [(ru0, rv0), (ru1, rv0), (ru1, rv1), (ru0, rv1)]
    nfc_in_ccw = [(nu0, nv0), (nu1, nv0), (nu1, nv1), (nu0, nv1)]
    holes_inner_f.append(list(reversed(nfc_out_ccw)))

    # Emite face frontal interna (w = W, normal +w p/ dentro da cavidade -> flip=True!)
    mesh.add_planar_face_with_holes(fpt(0, 0, W), u_ax, v_ax, inner_f, holes_inner_f, flip=True)

    # Paredes externas das guias PN532 (w = W -> NFC_RAIL_H, normal p/ fora das guias!)
    for i in range(4):
        a, b = nfc_out_ccw[i], nfc_out_ccw[(i + 1) % 4]
        mesh.add_poly([fpt(a[0], a[1], W), fpt(a[0], a[1], D.NFC_RAIL_H),
                       fpt(b[0], b[1], D.NFC_RAIL_H), fpt(b[0], b[1], W)])
    # Topo das guias PN532 (moldura entre nfc_out e nfc_in em w = NFC_RAIL_H, normal +w -> flip=True!)
    mesh.add_planar_face_with_holes(
        fpt(0, 0, D.NFC_RAIL_H), u_ax, v_ax,
        nfc_out_ccw, [list(reversed(nfc_in_ccw))], flip=True,
    )
    # Paredes internas do bolso PN532 descendo de w = NFC_RAIL_H ate w = 1.2 mm (normal p/ dentro!)
    for i in range(4):
        a, b = nfc_in_ccw[i], nfc_in_ccw[(i + 1) % 4]
        mesh.add_poly([fpt(a[0], a[1], D.NFC_WALL_T), fpt(b[0], b[1], D.NFC_WALL_T),
                       fpt(b[0], b[1], D.NFC_RAIL_H), fpt(a[0], a[1], D.NFC_RAIL_H)])
    # Fundo do bolso PN532 em w = 1.2 mm (normal +w -> ordem reversa de nfc_in_ccw!)
    mesh.add_poly([fpt(u, v, D.NFC_WALL_T) for u, v in reversed(nfc_in_ccw)])

    # ------------------------------------------------------------------
    # 3. BASE PLANA (Z = 28.000 EXATO!) + PISO INTERNO (Z = 31.0) + DS3231 + BOSSES
    # ------------------------------------------------------------------
    # Face externa inferior (Z = 28.0, normal -Z)
    base_out = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    cslot_ccw = [
        (D.PANEL_CABLE_X0, D.PANEL_CABLE_Y0),
        (D.PANEL_CABLE_X1, D.PANEL_CABLE_Y0),
        (D.PANEL_CABLE_X1, D.PANEL_CABLE_Y1),
        (D.PANEL_CABLE_X0, D.PANEL_CABLE_Y1),
    ]
    holes_z0 = [list(reversed(cslot_ccw))]
    for px, py in D.PANEL_MOUNT_HOLES:
        holes_z0.append(circle_ring_2d(px, py, D.M3_CLEAR_D, n_sides=12, ccw=False))
    mesh.add_planar_face_with_holes((0, 0, Z0), (1, 0, 0), (0, 1, 0), base_out, holes_z0, flip=True)

    # Tunel do rasgo de cabos (Z = 28 -> 31)
    for i in range(4):
        a, b = cslot_ccw[i], cslot_ccw[(i + 1) % 4]
        mesh.add_poly([(a[0], a[1], Z0), (a[0], a[1], IZ0),
                       (b[0], b[1], IZ0), (b[0], b[1], Z0)])

    # Bosses traseiros inferiores da tampa do painel (R1 e R3: Y = 113..120, Z = 31..38)
    RB_Y0 = 113.0
    RB_Z_BOT_TOP = 38.0
    RB_Z_TOP_BOT = 74.0
    r_bosses_x = [(42.5, 48.5), (150.5, 156.5)]  # centrados em 45.5 e 153.5

    # Piso interno Z = 31.0 com recorte na borda traseira Y=120 para R1 e R3
    floor_outer = [
        (IX0, Q0[0]), (IX1, Q0[0]),
        (IX1, Y1),
        (r_bosses_x[1][1], Y1), (r_bosses_x[1][1], RB_Y0),
        (r_bosses_x[1][0], RB_Y0), (r_bosses_x[1][0], Y1),
        (r_bosses_x[0][1], Y1), (r_bosses_x[0][1], RB_Y0),
        (r_bosses_x[0][0], RB_Y0), (r_bosses_x[0][0], Y1),
        (IX0, Y1),
    ]
    holes_iz0 = [list(reversed(cslot_ccw))]

    # 4 torres M3 de fixacao na base (com porca M3 cativa no topo!)
    for px, py in D.PANEL_MOUNT_HOLES:
        bh = 4.5
        holes_iz0.append([(px - bh, py - bh), (px - bh, py + bh),
                          (px + bh, py + bh), (px + bh, py - bh)])
        _add_captive_nut_floor_boss(mesh, px, py, Z0, IZ0, z_top=37.5, boss_half=bh)

    # Berco vertical do DS3231 ZS-042 (39 x 23 x 15 mm, aberto em +Y p/ troca da CR2032!)
    # U-shape de paredes de 2.0 mm: X=48.5..91.5, Y=102..119, Z=31..52 (folga 1.5 mm p/ speaker!)
    rx0, rx1 = D.RTC_X0, D.RTC_X1          # 50.5 .. 89.5
    ry0, ry1 = D.RTC_Y0, D.RTC_Y1          # 104.0 .. 119.0
    rz1 = D.RTC_Z1                         # 52.0 (21 mm altura das paredes)
    rtc_u_ccw = [
        (rx0 - 2.0, ry0 - 2.0), (rx1 + 2.0, ry0 - 2.0),
        (rx1 + 2.0, ry1), (rx1, ry1),
        (rx1, ry0), (rx0, ry0),
        (rx0, ry1), (rx0 - 2.0, ry1),
    ]
    holes_iz0.append(list(reversed(rtc_u_ccw)))

    # Emite piso interno Z = 31.0 (normal +Z)
    mesh.add_planar_face_with_holes((0, 0, IZ0), (1, 0, 0), (0, 1, 0), floor_outer, holes_iz0, flip=False)

    # Extruda o berco em U do DS3231 de Z = 31.0 ate Z = 52.0
    n_u = len(rtc_u_ccw)
    for i in range(n_u):
        a, b = rtc_u_ccw[i], rtc_u_ccw[(i + 1) % n_u]
        mesh.add_poly([(a[0], a[1], IZ0), (b[0], b[1], IZ0),
                       (b[0], b[1], rz1), (a[0], a[1], rz1)])
    mesh.add_planar_face_with_holes((0, 0, rz1), (1, 0, 0), (0, 1, 0), rtc_u_ccw, [], flip=False)

    # ------------------------------------------------------------------
    # 4. TETO HORIZONTAL (Z = 84.0 externo, Z = 81.0 interno com R2 e R4)
    # ------------------------------------------------------------------
    mesh.add_poly([(X0, P3[0], Z1), (X1, P3[0], Z1), (X1, Y1, Z1), (X0, Y1, Z1)])

    roof_inner = [
        (IX0, Q3[0]), (IX1, Q3[0]),
        (IX1, Y1),
        (r_bosses_x[1][1], Y1), (r_bosses_x[1][1], RB_Y0),
        (r_bosses_x[1][0], RB_Y0), (r_bosses_x[1][0], Y1),
        (r_bosses_x[0][1], Y1), (r_bosses_x[0][1], RB_Y0),
        (r_bosses_x[0][0], RB_Y0), (r_bosses_x[0][0], Y1),
        (IX0, Y1),
    ]
    mesh.add_planar_face_with_holes((0, 0, IZ1), (1, 0, 0), (0, 1, 0), roof_inner, [], flip=True)

    # ------------------------------------------------------------------
    # 5. PAREDES LATERAIS TRAPEZOIDAIS (X=0..3 com janelas CYD, X=157..160 lisa)
    # ------------------------------------------------------------------
    # Base 2D no plano Y-Z: u_yz = +Y, v_yz = +Z -> u_yz x v_yz = +X!
    outer_trap = [P0, P1, P2, P3]
    inner_trap = [Q0, Q1, Q2, Q3]

    # 2 janelas inclinadas a 35 deg na parede esquerda (microSD + Micro-USB/RST/BOOT)
    side_holes_ccw = []
    for sv0, sv1, sw0, sw1 in D.CYD_SIDE_SLOTS_VW:
        pts_yz = [
            (fpt(0, sv0, sw0)[1], fpt(0, sv0, sw0)[2]),
            (fpt(0, sv0, sw1)[1], fpt(0, sv0, sw1)[2]),
            (fpt(0, sv1, sw1)[1], fpt(0, sv1, sw1)[2]),
            (fpt(0, sv1, sw0)[1], fpt(0, sv1, sw0)[2]),
        ]
        # Garante CCW em (Y, Z)
        if ((pts_yz[1][0] - pts_yz[0][0]) * (pts_yz[2][1] - pts_yz[0][1])
                - (pts_yz[1][1] - pts_yz[0][1]) * (pts_yz[2][0] - pts_yz[0][0])) < 0:
            pts_yz.reverse()
        side_holes_ccw.append(pts_yz)

    side_holes_cw = [list(reversed(h)) for h in side_holes_ccw]
    # Parede esquerda externa (X=0, normal -X -> flip=True)
    mesh.add_planar_face_with_holes((X0, 0, 0), (0, 1, 0), (0, 0, 1), outer_trap, side_holes_cw, flip=True)
    # Parede esquerda interna (X=3, normal +X -> flip=False)
    mesh.add_planar_face_with_holes((IX0, 0, 0), (0, 1, 0), (0, 0, 1), inner_trap, side_holes_cw, flip=False)
    # Tuneis das 2 janelas laterais (X=0 -> X=3)
    for h_ccw in side_holes_ccw:
        for i in range(4):
            a, b = h_ccw[i], h_ccw[(i + 1) % 4]
            mesh.add_poly([(X0, a[0], a[1]), (IX0, a[0], a[1]),
                           (IX0, b[0], b[1]), (X0, b[0], b[1])])

    # Parede direita externa (X=160, normal +X) e interna (X=157, normal -X)
    mesh.add_planar_face_with_holes((X1, 0, 0), (0, 1, 0), (0, 0, 1), outer_trap, [], flip=False)
    mesh.add_planar_face_with_holes((IX1, 0, 0), (0, 1, 0), (0, 0, 1), inner_trap, [], flip=True)

    # ------------------------------------------------------------------
    # 6. 4 BOSSES TRASEIROS DA TAMPA DO PAINEL (R1..R4) + MOLDURA TRASEIRA Y=120
    # ------------------------------------------------------------------
    # Cada boss (rx0..rx1, Y=113..120, zb..zt) tem furo cego M3 (O2.9 mm) entrando por Y=120!
    boss_defs = [
        (r_bosses_x[0][0], r_bosses_x[0][1], IZ0, RB_Z_BOT_TOP, D.PANEL_LID_HOLES_XZ[0], True),
        (r_bosses_x[0][0], r_bosses_x[0][1], RB_Z_TOP_BOT, IZ1, D.PANEL_LID_HOLES_XZ[1], False),
        (r_bosses_x[1][0], r_bosses_x[1][1], IZ0, RB_Z_BOT_TOP, D.PANEL_LID_HOLES_XZ[2], True),
        (r_bosses_x[1][0], r_bosses_x[1][1], RB_Z_TOP_BOT, IZ1, D.PANEL_LID_HOLES_XZ[3], False),
    ]
    rear_holes_cw = []
    for bx0, bx1, zb, zt, (hx, hz), is_bottom in boss_defs:
        # 3 faces internas do boss apontando p/ fora do boss (para dentro da cavidade!)
        mesh.add_poly([(bx0, Y1, zb), (bx0, RB_Y0, zb), (bx0, RB_Y0, zt), (bx0, Y1, zt)])  # -X
        mesh.add_poly([(bx1, RB_Y0, zb), (bx1, Y1, zb), (bx1, Y1, zt), (bx1, RB_Y0, zt)])  # +X
        mesh.add_poly([(bx0, RB_Y0, zb), (bx1, RB_Y0, zb), (bx1, RB_Y0, zt), (bx0, RB_Y0, zt)])  # -Y
        if is_bottom:
            mesh.add_poly([(bx0, RB_Y0, zt), (bx1, RB_Y0, zt), (bx1, Y1, zt), (bx0, Y1, zt)])  # +Z
        else:
            mesh.add_poly([(bx0, Y1, zb), (bx1, Y1, zb), (bx1, RB_Y0, zb), (bx0, RB_Y0, zb)])  # -Z

        # Furo M3 entrando em -Y a partir de Y=120 ate Y=114.2 (profundidade 5.8 mm)
        ring_ccw = circle_ring_2d(hx, hz, D.M3_TAP_D, n_sides=12, ccw=True)
        rear_holes_cw.append(list(reversed(ring_ccw)))
        y_end = RB_Y0 + 1.2
        # No plano X-Z olhando de +Y: u=+X, v=+Z -> u x v = -Y!
        # Logo um anel CCW em (X,Z) tem normal -Y (apontando p/ fundo do furo)
        # Tubo: conectar Y=y_end ate Y=Y1 com normal p/ dentro do furo
        r_back = [(x, Y1, z) for x, z in ring_ccw]
        r_front = [(x, y_end, z) for x, z in ring_ccw]
        # Como r_back tem Y > r_front e ring_ccw gira CCW em (X,Z) (eixo -Y),
        # invertendo a ordem do anel gira em torno de +Y -> add_tube_between_rings(r_front, r_back)
        r_back_rev = list(reversed(r_back))
        r_front_rev = list(reversed(r_front))
        add_tube_between_rings(mesh, r_front_rev, r_back_rev, inward=True)
        # Fundo do furo cego em y_end (normal +Y apontando p/ fora do furo!)
        mesh.add_poly(r_front_rev)

    # Moldura traseira em Y = 120.0 (normal +Y! Como u=+X, v=+Z -> u x v = -Y -> flip=True!)
    rear_outer = [(X0, Z0), (X1, Z0), (X1, Z1), (X0, Z1)]
    # Contorno interno da cavidade em Y=120 contornando os 4 bosses R1..R4 (CCW em X,Z)
    rear_cav_ccw = [
        (IX0, IZ0),
        (r_bosses_x[0][0], IZ0), (r_bosses_x[0][0], RB_Z_BOT_TOP),
        (r_bosses_x[0][1], RB_Z_BOT_TOP), (r_bosses_x[0][1], IZ0),
        (r_bosses_x[1][0], IZ0), (r_bosses_x[1][0], RB_Z_BOT_TOP),
        (r_bosses_x[1][1], RB_Z_BOT_TOP), (r_bosses_x[1][1], IZ0),
        (IX1, IZ0),
        (IX1, IZ1),
        (r_bosses_x[1][1], IZ1), (r_bosses_x[1][1], RB_Z_TOP_BOT),
        (r_bosses_x[1][0], RB_Z_TOP_BOT), (r_bosses_x[1][0], IZ1),
        (r_bosses_x[0][1], IZ1), (r_bosses_x[0][1], RB_Z_TOP_BOT),
        (r_bosses_x[0][0], RB_Z_TOP_BOT), (r_bosses_x[0][0], IZ1),
        (IX0, IZ1),
    ]
    all_rear_holes = [list(reversed(rear_cav_ccw))] + rear_holes_cw
    mesh.add_planar_face_with_holes((0, Y1, 0), (1, 0, 0), (0, 0, 1), rear_outer, all_rear_holes, flip=True)

    mesh.finalize_polys()
    return mesh


# ===========================================================================
# PECA 03: BRACO CAMERA ESP32-S3 (DEITADO EM X=0, 161 x 170 x 94 mm, 0% SUPORTES)
# ===========================================================================

def _emit_optical_cone_and_collar(mesh):
    """Patch central (X=46..70, Y=21..45, Z=200..204): cone 45 deg O10->O18 + colar 8.4x8.4."""
    x0, x1 = 46.0, 70.0
    y0, y1 = 21.0, 45.0
    z0, z1 = D.S3_Z0, D.S3_CAV_Z0            # 200.0 .. 204.0
    cx, cy = D.QR_CX, D.QR_CY                # 58.0, 33.0

    outer = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    r_bot = circle_ring_2d(cx, cy, D.CONE_BOT_D, n_sides=16, ccw=True)
    r_top = circle_ring_2d(cx, cy, D.CONE_TOP_D, n_sides=16, ccw=True)
    r_seat = circle_ring_2d(cx, cy, D.COLLAR_SEAT_D, n_sides=16, ccw=True)

    # 1) Face inferior do piso optico (Z=200, normal -Z) com furo O18 mm
    mesh.add_planar_face_with_holes((0, 0, z0), (1, 0, 0), (0, 1, 0),
                                    outer, [list(reversed(r_bot))], flip=True)

    # 2) Cone 45 deg anti-vinhetamento (Z=200 O18 -> Z=204 O10)
    add_tube_between_rings(
        mesh,
        [(x, y, z0) for x, y in r_bot],
        [(x, y, z1) for x, y in r_top],
        inward=True,
    )

    # 3) Anel inferior da prateleira de apoio do sensor (Z=204, O8..O10, normal -Z)
    mesh.add_planar_face_with_holes((0, 0, z1), (1, 0, 0), (0, 1, 0),
                                    r_top, [list(reversed(r_seat))], flip=True)

    # 4) Furo da lente (O8.0 mm, Z=204..205)
    z_seat = D.COLLAR_SEAT_Z1  # 205.0
    z_col = D.COLLAR_Z1        # 209.5
    add_tube_between_rings(
        mesh,
        [(x, y, z1) for x, y in r_seat],
        [(x, y, z_seat) for x, y in r_seat],
        inward=True,
    )

    # 5) Degrau interno do colar (Z=205: quadrado 8.4x8.4 menos O8.0, normal +Z)
    hi = D.COLLAR_INNER / 2.0                # 4.2
    ho = hi + D.COLLAR_WALL                  # 6.6
    ci_x0, ci_x1 = cx - hi, cx + hi          # 53.8 .. 62.2
    ci_y0, ci_y1 = cy - hi, cy + hi          # 28.8 .. 37.2
    co_x0, co_x1 = cx - ho, cx + ho          # 51.4 .. 64.6
    co_y0, co_y1 = cy - ho, cy + ho          # 26.4 .. 39.6
    ramp_x0 = co_x0 - 4.5                    # 46.9 (> 46.0!) rampa 45 deg de apoio p/ impressao em X=0!

    sq_in = [(ci_x0, ci_y0), (ci_x1, ci_y0), (ci_x1, ci_y1), (ci_x0, ci_y1)]
    sq_out = [(co_x0, co_y0), (co_x1, co_y0), (co_x1, co_y1), (co_x0, co_y1)]
    sq_foot = [(ramp_x0, co_y0), (co_x1, co_y0), (co_x1, co_y1), (ramp_x0, co_y1)]

    mesh.add_planar_face_with_holes((0, 0, z_seat), (1, 0, 0), (0, 1, 0),
                                    sq_in, [list(reversed(r_seat))], flip=False)

    # 6) 4 paredes internas do colar 8.4x8.4 (Z=205..209.5, normais p/ dentro)
    for i in range(4):
        a, b = sq_in[i], sq_in[(i + 1) % 4]
        mesh.add_poly([(a[0], a[1], z_seat), (a[0], a[1], z_col),
                       (b[0], b[1], z_col), (b[0], b[1], z_seat)])

    # 7) Topo do colar (Z=209.5: sq_out menos sq_in, normal +Z)
    mesh.add_planar_face_with_holes((0, 0, z_col), (1, 0, 0), (0, 1, 0),
                                    sq_out, [list(reversed(sq_in))], flip=False)

    # 8) Paredes externas do colar + rampa 45 deg em -X (X=46.9..51.4, Z=204..208.5)
    z_ramp = z1 + 4.5  # 208.5
    # Direita (+X = co_x1)
    mesh.add_poly([(co_x1, co_y0, z1), (co_x1, co_y1, z1),
                   (co_x1, co_y1, z_col), (co_x1, co_y0, z_col)])
    # Faixa esquerda acima da rampa (-X = co_x0, Z=208.5..209.5)
    mesh.add_poly([(co_x0, co_y1, z_ramp), (co_x0, co_y0, z_ramp),
                   (co_x0, co_y0, z_col), (co_x0, co_y1, z_col)])
    # Rampa 45 deg (-X/+Z)
    mesh.add_poly([(ramp_x0, co_y1, z1), (ramp_x0, co_y0, z1),
                   (co_x0, co_y0, z_ramp), (co_x0, co_y1, z_ramp)])
    # Frente (-Y = co_y0): pentagono (ramp_x0,204) -> (co_x1,204) -> (co_x1,209.5) -> (co_x0,209.5) -> (co_x0,208.5)
    mesh.add_poly([
        (ramp_x0, co_y0, z1), (co_x1, co_y0, z1),
        (co_x1, co_y0, z_col), (co_x0, co_y0, z_col), (co_x0, co_y0, z_ramp),
    ])
    # Tras (+Y = co_y1): pentagono espelhado
    mesh.add_poly([
        (co_x1, co_y1, z1), (ramp_x0, co_y1, z1),
        (co_x0, co_y1, z_ramp), (co_x0, co_y1, z_col), (co_x1, co_y1, z_col),
    ])

    # 9) Topo do piso ao redor do colar+rampa (Z=204, normal +Z)
    mesh.add_planar_face_with_holes((0, 0, z1), (1, 0, 0), (0, 1, 0),
                                    outer, [list(reversed(sq_foot))], flip=False)


def _make_oblique_led_patch(x0, x1, y0, y1, cx_top, cx_bot, cy):
    """Gera funcao emissora de furo LED O5.4 mm inclinado a 45 deg (iluminacao anti-glare)."""
    def emit(mesh):
        z0, z1 = D.S3_Z0, D.S3_CAV_Z0
        outer = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        r_top = circle_ring_2d(cx_top, cy, D.LED_HOLE_D, n_sides=12, ccw=True)
        r_bot = circle_ring_2d(cx_bot, cy, D.LED_HOLE_D, n_sides=12, ccw=True)
        mesh.add_planar_face_with_holes((0, 0, z1), (1, 0, 0), (0, 1, 0),
                                        outer, [list(reversed(r_top))], flip=False)
        mesh.add_planar_face_with_holes((0, 0, z0), (1, 0, 0), (0, 1, 0),
                                        outer, [list(reversed(r_bot))], flip=True)
        add_tube_between_rings(
            mesh,
            [(x, y, z0) for x, y in r_bot],
            [(x, y, z1) for x, y in r_top],
            inward=True,
        )
    return emit


def construir_braco():
    """Imprime DEITADO EM X=0 (161 x 170 x 94 mm <= 180x180, fibras continuas no L, 0% suportes)."""
    g = ConformalGrid("03_braco_camera_s3")
    zf0 = D.ARM_Z0                      # 60.0
    zf1 = D.ARM_Z0 + D.ARM_FLANGE_H     # 65.0

    # 1) Flange largo de base (42 x 42 x 5 mm, flush em X=0)
    g.add_box(D.MAST_X0, D.MAST_X1, D.MAST_Y0, D.MAST_Y1, zf0, zf1)

    # 2) Coluna vertical do mastro (X: 0..22, Y: 134..156, Z: 65..222)
    g.add_box(D.COL_X0, D.COL_X1, D.COL_Y0, D.COL_Y1, zf1, D.ARM_BEAM_Z1)

    # 3) Braco horizontal para frente (X: 0..22): trecho longo Z=200..222 (leve!)
    #    e base de apoio sob o cabecote S3 (Y=11..55, Z=200..230 -> 100% apoiado em X=0 sem suporte!)
    g.add_box(D.COL_X0, D.COL_X1, D.S3_Y1, D.COL_Y0, D.S3_Z0, D.ARM_BEAM_Z1)
    g.add_box(D.COL_X0, D.COL_X1, D.S3_Y0, D.S3_Y1, D.S3_Z0, D.S3_Z1)

    # 4) Nervura diagonal 45 deg no cotovelo (X: 0..12, Y: 100..134, Z: 166..200) -> CAD-14!
    # Mantem triangulo superior-traseiro: (134 - y) + (200 - z) <= 34  <=> -y - z <= -300
    g.add_halfspace_box(0.0, 12.0, 100.0, D.COL_Y0, 166.0, D.S3_Z0, (0.0, -1.0, -1.0, -300.0))

    # 5) Pequeno reforco 45 deg na base da coluna (sem obstruir os 4 furos M3 externos!)
    # Lado +X da coluna (X: 22..28, Y: 138..152, Z: 65..71 -> x + z <= 93)
    g.add_halfspace_box(D.COL_X1, 28.0, 138.0, 152.0, zf1, 71.0, (1.0, 0.0, 1.0, 93.0))

    # 6) Cabecote ESP32-S3-CAM centrado em (QR_CX=58, QR_CY=33): interno 66 x 38 x 26 mm!
    g.add_box(D.S3_X0, D.S3_X1, D.S3_Y0, D.S3_Y1, D.S3_Z0, D.S3_Z1)
    g.sub_box(D.S3_CAV_X0, D.S3_CAV_X1, D.S3_CAV_Y0, D.S3_CAV_Y1, D.S3_CAV_Z0, D.S3_Z1)

    # 7) Canaleta de cabeamento continua 10 x 10 mm (aberta em +X -> 0 suportes!)
    # Subida vertical (Z: 60..218) + trecho horizontal no braco (Y: 28..150, Z: 208..218)
    g.sub_box(D.CH_X0, D.CH_X1, D.CH_Y0, D.CH_Y1, zf0, 218.0)
    g.sub_box(D.CH_X0, D.CH_X1, 28.0, D.CH_Y1, 208.0, 218.0)
    # Portal de entrada dos 3 fios (5V, GND, UART TX) para dentro da cavidade S3 (X: 22..25)
    g.sub_box(D.S3_X0, D.S3_CAV_X0, 28.0, 38.0, 208.0, 218.0)
    # 3 pares de entalhes para abracadeiras/clipes de retencao ao longo da canaleta vertical
    for zc in (95.0, 135.0, 175.0):
        g.sub_box(18.0, D.COL_X1, D.COL_Y0, D.CH_Y0, zc, zc + 3.0)
        g.sub_box(18.0, D.COL_X1, D.CH_Y1, D.COL_Y1, zc, zc + 3.0)

    # 8) 4 furos M3 EXTERNOS no flange da base (acessiveis por cima com chave!)
    for mx, my in D.MAST_MOUNT_HOLES:
        g.sub_oct_hole_z(mx, my, D.M3_CLEAR_D, zf0, zf1)

    # 9) Janela lateral direita USB-C + botao BOOT (X=91..94) com chanfros internos 45 deg (0 suportes!)
    # Abre a face +X em Y=22..44, Z=207..230 (aberto p/ cima +Z e fechado pela tampa 07 -> 0 pontes!)
    g.sub_box(D.S3_CAV_X1, D.S3_X1, D.S3_USB_Y0, D.S3_USB_Y1, D.S3_USB_Z0, D.S3_Z1)
    # Chanfros 45 deg sob os batentes laterais da face +X (X=86..91) p/ imprimir em X=0 sem suporte!
    # Batente frente (Y=14..22, X=86..91): mantem (x-86) + (y-14) >= 8 -> nao, lado Y=14 e parede solida!
    # Em X=86..91, Y=14..22, cresce de Y=14 (X=86) ate Y=22 (X=91): mantem (y-14) <= (x-86)*8/5 -> y - 1.6*x <= -123.6
    # Melhor ainda: chanfro exato 45 deg de 8 mm em X (X=83..91) para 8 mm em Y (Y=14..22 e Y=44..52)!
    # Frente (X=83..91, Y=14..22, Z=204..230): mantem (y - 14) <= (x - 83)  <=> -x + y <= -69
    g.add_halfspace_box(83.0, D.S3_CAV_X1, D.S3_CAV_Y0, D.S3_USB_Y0, D.S3_CAV_Z0, D.S3_Z1,
                        (-1.0, 1.0, 0.0, -69.0))
    # Tras (X=83..91, Y=44..52, Z=204..230): mantem (52 - y) <= (x - 83)  <=> -x - y <= -135
    g.add_halfspace_box(83.0, D.S3_CAV_X1, D.S3_USB_Y1, D.S3_CAV_Y1, D.S3_CAV_Z0, D.S3_Z1,
                        (-1.0, -1.0, 0.0, -135.0))
    # Abaixo da janela USB (Z=204..207, X=88..91, Y=22..44): chanfro 45 deg (3 mm em X x 3 mm em Z)!
    # Mantem (z - 204) <= (x - 88)  <=> -x + z <= 116
    g.add_halfspace_box(88.0, D.S3_CAV_X1, D.S3_USB_Y0, D.S3_USB_Y1, D.S3_CAV_Z0, D.S3_USB_Z0,
                        (-1.0, 0.0, 1.0, 116.0))

    # 10) Venezianas termicas (< 2.0 mm a prova de dedo) nas paredes -Y e +Y do cabecote S3
    for i in range(6):
        vx0 = 36.0 + i * 7.5
        vx1 = vx0 + D.VENT_SLOT_W  # 1.8 mm < 2.0 mm!
        g.sub_box(vx0, vx1, D.S3_Y0, D.S3_CAV_Y0, 211.0, 223.0)
        g.sub_box(vx0, vx1, D.S3_CAV_Y1, D.S3_Y1, 211.0, 223.0)

    # 11) 4 abas externas superiores p/ tampa 07_tampa_s3 (fora da cavidade 66x38!)
    # Com chanfros 45 deg no lado -X (X=24..29 e X=72..77) p/ 0 suportes deitado em X=0!
    for tx, ty in D.S3_LID_HOLES_XY:
        ax0, ax1 = tx - 5.0, tx + 5.0
        ch_dx = min(6.0, ax0 - D.COL_X1)  # para tx=34: ax0=29, COL_X1=22 -> ch_dx=6.0 (sem invadir X<=22!)
        if ty < D.QR_CY:
            ay0, ay1 = D.S3_TAB_Y0, D.S3_Y0  # Y: 5 .. 11 (6 mm)
            g.add_box(ax0, ax1, ay0, ay1, 224.0, D.S3_Z1)
            # Chanfro 45 deg em -X: (ay1 - y)/6 <= (x - (ax0 - ch_dx))/ch_dx
            # <=> -6*x - ch_dx*y <= -6*(ax0 - ch_dx) - ch_dx*ay1
            g.add_halfspace_box(ax0 - ch_dx, ax0, ay0, ay1, 224.0, D.S3_Z1,
                                (-6.0, -ch_dx, 0.0, -6.0 * (ax0 - ch_dx) - ch_dx * ay1))
        else:
            ay0, ay1 = D.S3_Y1, D.S3_TAB_Y1  # Y: 55 .. 61 (6 mm)
            g.add_box(ax0, ax1, ay0, ay1, 224.0, D.S3_Z1)
            # Chanfro 45 deg em -X: (y - ay0)/6 <= (x - (ax0 - ch_dx))/ch_dx
            # <=> -6*x + ch_dx*y <= -6*(ax0 - ch_dx) + ch_dx*ay0
            g.add_halfspace_box(ax0 - ch_dx, ax0, ay0, ay1, 224.0, D.S3_Z1,
                                (-6.0, ch_dx, 0.0, -6.0 * (ax0 - ch_dx) + ch_dx * ay0))
        g.sub_oct_hole_z(tx, ty, D.M3_TAP_D, 224.0, D.S3_Z1)

    # 12) 3 Patches no piso optico (Z=200..204): Cone 45 deg + Colar 8.4x8.4 + 2x LEDs 45 deg!
    g.add_z_patch(46.0, 70.0, 21.0, 45.0, D.S3_Z0, D.S3_CAV_Z0, _emit_optical_cone_and_collar)
    g.add_z_patch(
        31.0, 45.0, 27.0, 39.0, D.S3_Z0, D.S3_CAV_Z0,
        _make_oblique_led_patch(31.0, 45.0, 27.0, 39.0,
                                D.QR_CX - D.LED_OFFSET_X,
                                D.QR_CX - D.LED_OFFSET_X + D.LED_SHIFT_45,
                                D.QR_CY),
    )
    g.add_z_patch(
        71.0, 85.0, 27.0, 39.0, D.S3_Z0, D.S3_CAV_Z0,
        _make_oblique_led_patch(71.0, 85.0, 27.0, 39.0,
                                D.QR_CX + D.LED_OFFSET_X,
                                D.QR_CX + D.LED_OFFSET_X - D.LED_SHIFT_45,
                                D.QR_CY),
    )

    return g.build()


# ===========================================================================
# PECA 04: PEDESTAL DO MASTRO (42 x 42 x 32 mm, PORCAS M3 CATIVAS, 0% SUPORTES)
# ===========================================================================

def construir_pedestal():
    """Eleva o flange do mastro para Z=60 -> lente em d=175 mm e braco com 170 mm <= 176 mm!"""
    g = ConformalGrid("04_pedestal_mastro")
    z0, z1 = D.PEDESTAL_Z0, D.PEDESTAL_Z1  # 28.0 .. 60.0

    g.add_box(D.MAST_X0, D.MAST_X1, D.MAST_Y0, D.MAST_Y1, z0, z1)
    # Conduto central de cabos 16 x 16 mm (alinhado 100% com a base e o braco!)
    g.sub_box(D.MAST_CABLE_X0, D.MAST_CABLE_X1, D.MAST_CABLE_Y0, D.MAST_CABLE_Y1, z0, z1)

    # 4 furos M3 verticais alinhados 0.000 mm com Base (01) e Braco (03)
    # + 8 rasgos laterais de porcas M3 cativas (4 embaixo p/ Base, 4 em cima p/ Braco!)
    nh = D.M3_NUT_AF / 2.0
    for mx, my in D.MAST_MOUNT_HOLES:
        g.sub_oct_hole_z(mx, my, D.M3_CLEAR_D, z0, z1)
        # Rasgo lateral abrindo para a borda externa -X ou +X
        if mx < D.MAST_CX:
            nx0, nx1 = D.MAST_X0, mx + nh
        else:
            nx0, nx1 = mx - nh, D.MAST_X1
        # Porca inferior (Z = 33.0 .. 35.8 -> parafuso M3x10 vindo da Base)
        g.sub_box(nx0, nx1, my - nh, my + nh, 33.0, 33.0 + D.M3_NUT_H)
        # Porca superior (Z = 52.0 .. 54.8 -> parafuso M3x12 vindo do Flange do Braco)
        g.sub_box(nx0, nx1, my - nh, my + nh, 52.0, 52.0 + D.M3_NUT_H)

    return g.build()


# ===========================================================================
# PECA 05: TAMPA INFERIOR (PES ANTIDERRAPANTES + ORELHAS DE BANCADA, 0% SUPORTES)
# ===========================================================================

def construir_tampa_inferior():
    """Chapa plana 3 mm (Z=0..3): imprime de cabeca p/ baixo (rebaixos dos pes p/ cima)."""
    g = ConformalGrid("05_tampa_inferior")
    z0, z1 = 0.0, D.COVER_T  # 0.0 .. 3.0

    # Corpo principal
    g.add_box(0.0, D.BASE_W, 0.0, D.BASE_D, z0, z1)

    # 2 orelhas laterais para ancoragem opcional na bancada escolar (total X = 177 mm <= 180!)
    g.add_box(-D.EAR_PROTRUDE, 0.0, D.EAR_Y0, D.EAR_Y1, z0, z1)
    g.add_box(D.BASE_W, D.BASE_W + D.EAR_PROTRUDE, D.EAR_Y0, D.EAR_Y1, z0, z1)
    for ex, ey in D.EAR_HOLES:
        g.sub_oct_hole_z(ex, ey, D.EAR_HOLE_D, z0, z1)

    # 4 rebaixos O12 x 1.5 mm para pes de borracha/silicone antiderrapantes (Z = 0..1.5)
    for fx, fy in D.FEET_XY:
        g.sub_oct_hole_z(fx, fy, D.FOOT_DIA, z0, D.FOOT_DEPTH)

    # 4 furos M3 alinhados 0.000 mm com a Base (01)
    for bx, by in D.BASE_COVER_HOLES:
        g.sub_oct_hole_z(bx, by, D.M3_CLEAR_D, z0, z1)

    return g.build()


# ===========================================================================
# PECA 06: TAMPA TRASEIRA DO PAINEL (RETENTOR PN532 + SPEAKER + VENTILACAO)
# ===========================================================================

def construir_tampa_painel():
    """Chapa traseira (Y=120..123): imprime deitada em Y=123 -> dedos/anel crescem p/ cima (0% sup.)."""
    g = ConformalGrid("06_tampa_painel")
    y_in = D.PANEL_Y1        # 120.0
    y_out = D.PANEL_LID_Y1   # 123.0

    # Tampa completa fechando 100% da eletronica do painel (X=0..160, Z=28..84)
    g.add_box(D.PANEL_X0, D.PANEL_X1, y_in, y_out, D.PANEL_Z0, D.PANEL_Z1)

    # 2 dedos retentores internos do PN532 (impedem a placa NFC de cair p/ tras - CAD-11!)
    for rx0, rx1, rz0, rz1 in D.NFC_RETAINERS_XZ:
        g.add_box(rx0, rx1, D.NFC_RETAINER_Y0, y_in, rz0, rz1)

    # Alojamento redondo/octogonal interno p/ Mini Alto-Falante 8 ohm O24 mm (GPIO 26 CYD)
    # 31.95 mm de distancia do PN532 -> zero interferencia magnetica na antena NFC!
    sx0, sx1 = D.SPK_CX - D.SPK_BOX_HALF, D.SPK_CX + D.SPK_BOX_HALF
    sz0, sz1 = D.SPK_CZ - D.SPK_BOX_HALF, D.SPK_CZ + D.SPK_BOX_HALF
    g.add_box(sx0, sx1, y_in - 5.0, y_in, sz0, sz1)
    g.sub_oct_hole_y(D.SPK_CX, D.SPK_CZ, D.SPK_DIA + 0.6, y_in - 5.0, y_in)
    # Grade acustica (< 2.0 mm a prova de dedo) atravessando a tampa no centro do speaker
    for k in range(-2, 3):
        gz0 = D.SPK_CZ + k * 4.0 - D.VENT_SLOT_W / 2.0
        gz1 = gz0 + D.VENT_SLOT_W
        half_w = 9.0 if abs(k) <= 1 else 6.0
        g.sub_box(D.SPK_CX - half_w, D.SPK_CX + half_w, y_in, y_out, gz0, gz1)

    # Venezianas de conveccao (< 2.0 mm a prova de dedo - CAD-19)
    for i in range(6):
        vx0 = 93.0 + i * 4.4
        g.sub_box(vx0, vx0 + D.VENT_SLOT_W, y_in, y_out, 56.0, 72.0)

    # 4 furos M3 (TODOS em X > 42, 100% fora da sombra do mastro -> troca facil da CR2032!)
    for hx, hz in D.PANEL_LID_HOLES_XZ:
        g.sub_oct_hole_y(hx, hz, D.M3_CLEAR_D, y_in, y_out)

    return g.build()


# ===========================================================================
# PECA 07: TAMPA SUPERIOR DO CABECOTE S3 (VENEZIANAS TERMICAS, 0% SUPORTES)
# ===========================================================================

def construir_tampa_s3():
    """Chapa plana 3 mm (Z=230..233): imprime plana em 12 min com 0% suportes."""
    g = ConformalGrid("07_tampa_s3")
    z0, z1 = D.S3_LID_Z0, D.S3_LID_Z1  # 230.0 .. 233.0

    # Corpo principal cobrindo o cabecote S3 (72 x 44 mm)
    g.add_box(D.S3_X0, D.S3_X1, D.S3_Y0, D.S3_Y1, z0, z1)

    # 4 abas alinhadas com as abas externas do braco (Peca 03)
    for tx, ty in D.S3_LID_HOLES_XY:
        ax0, ax1 = tx - 5.0, tx + 5.0
        if ty < D.QR_CY:
            g.add_box(ax0, ax1, D.S3_TAB_Y0, D.S3_Y0, z0, z1)
        else:
            g.add_box(ax0, ax1, D.S3_Y1, D.S3_TAB_Y1, z0, z1)
        g.sub_oct_hole_z(tx, ty, D.M3_CLEAR_D, z0, z1)

    # 7 frestas de exaustao termica (< 2.0 mm a prova de dedo) sobre a ESP32-S3
    for i in range(7):
        vx0 = 37.0 + i * 6.5
        g.sub_box(vx0, vx0 + D.VENT_SLOT_W, D.QR_CY - 12.0, D.QR_CY + 12.0, z0, z1)

    return g.build()


# ===========================================================================
# DESENHO TECNICO ORTOGRAFICO EM SVG (100% SINCRONIZADO COM dimensoes_v2.py)
# ===========================================================================

def gerar_svg(stats):
    os.makedirs(os.path.dirname(PATH_SVG), exist_ok=True)
    S = 1.65  # escala px/mm nas vistas ortograficas

    def fx(x):
        return x * S

    def fz(z):
        return (240.0 - z) * S

    def fy(y):
        return y * S

    # Coordenadas chave calculadas diretamente de dimensoes_v2.py
    cyd_x0 = D.CYD_WIN_U0
    cyd_w = D.CYD_WIN_W
    cyd_z0 = D.PANEL_Z0 + D.CYD_WIN_V0 * D.PANEL_COS
    cyd_z1 = D.PANEL_Z0 + D.CYD_WIN_V1 * D.PANEL_COS
    nfc_z0 = D.PANEL_Z0 + D.NFC_V0 * D.PANEL_COS
    nfc_z1 = D.PANEL_Z0 + D.NFC_V1 * D.PANEL_COS

    total_mass = sum(s["mass_g"] for s in stats)
    rows_svg = []
    for i, s in enumerate(stats):
        y_row = 50 + i * 20
        bx0, bx1, by0, by1, bz0, bz1 = s["bbox"]
        rows_svg.append(
            f'    <text x="18" y="{y_row}" fill="#e2e8f0" font-size="11.5">'
            f'{i+1}. {s["file"]:30s} | {bx1-bx0:5.1f} x {by1-by0:5.1f} x {bz1-bz0:5.1f} mm | '
            f'{s["tris"]:5d} tris | ~{s["mass_g"]:4.1f} g | {s["note"]}</text>'
        )
    rows_block = "\n".join(rows_svg)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240 860" width="1240" height="860" font-family="Consolas, monospace">
  <rect width="1240" height="860" fill="#0f172a"/>
  <rect x="14" y="14" width="1212" height="832" fill="none" stroke="#334155" stroke-width="2" rx="8"/>

  <!-- Cabecalho -->
  <text x="32" y="46" fill="#60a5fa" font-size="21" font-weight="bold">DEX0199 - PROJETO MECANICO 3D v2.0 (VALIDADO MANIFOLD &amp; DFM 0% SUPORTES)</text>
  <text x="32" y="68" fill="#94a3b8" font-size="12.5">Unidades: mm | Mesa min.: 180x180 mm (Bambu A1 Mini / Ender 3) | Fixacao: Porcas M3 cativas (5.6 mm) | Optica OV2640 VGA: d = {D.OPTICAL_DIST_D:.0f} mm | Massa PLA estimada: ~{total_mass:.0f} g</text>

  <!-- ==================== VISTA FRONTAL (X vs Z) ==================== -->
  <g transform="translate(55, 108)">
    <text x="0" y="-12" fill="#f8fafc" font-size="14" font-weight="bold">VISTA FRONTAL (X vs Z)</text>

    <!-- Tampa Inferior + Orelhas Bancada (Z=0..3) -->
    <rect x="{fx(-D.EAR_PROTRUDE):.1f}" y="{fz(D.COVER_T):.1f}" width="{fx(D.BASE_W + 2*D.EAR_PROTRUDE):.1f}" height="{fx(D.COVER_T):.1f}" fill="#475569" stroke="#94a3b8" stroke-width="1.2"/>
    <!-- Base (Z=3..28) -->
    <rect x="0" y="{fz(D.BASE_H):.1f}" width="{fx(D.BASE_W):.1f}" height="{fx(D.BASE_H - D.COVER_T):.1f}" fill="#1e293b" stroke="#60a5fa" stroke-width="2"/>
    <!-- Marca L rebaixada Berco QR -->
    <line x1="{fx(D.QR_CX - D.QR_TARGET/2):.1f}" y1="{fz(D.BASE_H):.1f}" x2="{fx(D.QR_CX + D.QR_TARGET/2):.1f}" y2="{fz(D.BASE_H):.1f}" stroke="#facc15" stroke-width="3"/>

    <!-- Pedestal Mastro (Z=28..60, X=0..42, atras) -->
    <rect x="{fx(D.MAST_X0):.1f}" y="{fz(D.PEDESTAL_Z1):.1f}" width="{fx(D.MAST_X1):.1f}" height="{fx(D.PEDESTAL_Z1 - D.PEDESTAL_Z0):.1f}" fill="#115e59" stroke="#2dd4bf" stroke-width="1.5" fill-opacity="0.5"/>
    <!-- Mastro vertical traseiro-esquerdo (X=0..24, Z=60..230) -->
    <rect x="{fx(D.COL_X0):.1f}" y="{fz(D.S3_Z1):.1f}" width="{fx(D.COL_X1):.1f}" height="{fx(D.S3_Z1 - D.ARM_Z0):.1f}" fill="#134e4a" stroke="#2dd4bf" stroke-width="2"/>
    <!-- Cabecote ESP32-S3 (X=22..94, Z=200..230) + Tampa S3 (Z=230..233) -->
    <rect x="{fx(D.S3_X0):.1f}" y="{fz(D.S3_Z1):.1f}" width="{fx(D.S3_X1 - D.S3_X0):.1f}" height="{fx(D.S3_Z1 - D.S3_Z0):.1f}" fill="#0f766e" stroke="#2dd4bf" stroke-width="2"/>
    <rect x="{fx(D.S3_X0):.1f}" y="{fz(D.S3_LID_Z1):.1f}" width="{fx(D.S3_X1 - D.S3_X0):.1f}" height="{fx(D.COVER_T):.1f}" fill="#14b8a6" stroke="#99f6e4" stroke-width="1"/>
    <text x="{fx(D.QR_CX):.1f}" y="{fz(215):.1f}" fill="#ccfbf1" font-size="10.5" text-anchor="middle">ESP32-S3-CAM</text>
    <text x="{fx(D.QR_CX):.1f}" y="{fz(206):.1f}" fill="#99f6e4" font-size="9" text-anchor="middle">66x38x26 int</text>
    <!-- Cone optico + 2x LEDs 45 deg -->
    <polygon points="{fx(D.QR_CX-5):.1f},{fz(D.S3_CAV_Z0):.1f} {fx(D.QR_CX+5):.1f},{fz(D.S3_CAV_Z0):.1f} {fx(D.QR_CX+9):.1f},{fz(D.S3_Z0):.1f} {fx(D.QR_CX-9):.1f},{fz(D.S3_Z0):.1f}" fill="#f87171"/>
    <line x1="{fx(D.QR_CX - D.LED_OFFSET_X):.1f}" y1="{fz(D.S3_CAV_Z0):.1f}" x2="{fx(D.QR_CX - 6):.1f}" y2="{fz(D.BASE_H):.1f}" stroke="#fde047" stroke-width="1" stroke-dasharray="3,3"/>
    <line x1="{fx(D.QR_CX + D.LED_OFFSET_X):.1f}" y1="{fz(D.S3_CAV_Z0):.1f}" x2="{fx(D.QR_CX + 6):.1f}" y2="{fz(D.BASE_H):.1f}" stroke="#fde047" stroke-width="1" stroke-dasharray="3,3"/>
    <!-- Eixo optico d = 175 mm -->
    <line x1="{fx(D.QR_CX):.1f}" y1="{fz(D.Z_LENS_PLANE):.1f}" x2="{fx(D.QR_CX):.1f}" y2="{fz(D.BASE_H):.1f}" stroke="#f87171" stroke-width="1.5" stroke-dasharray="5,4"/>
    <text x="{fx(D.QR_CX) + 8:.1f}" y="{fz(142):.1f}" fill="#fca5a5" font-size="11" font-weight="bold">d = {D.OPTICAL_DIST_D:.0f} mm</text>
    <text x="{fx(D.QR_CX) + 8:.1f}" y="{fz(132):.1f}" fill="#fca5a5" font-size="9.5">OV2640 VGA</text>

    <!-- Painel Frontal 35 deg (base EXATA em Z=28.000..84.000) -->
    <rect x="0" y="{fz(D.PANEL_Z1):.1f}" width="{fx(D.BASE_W):.1f}" height="{fx(D.PANEL_Z1 - D.PANEL_Z0):.1f}" fill="#172554" stroke="#38bdf8" stroke-width="2" fill-opacity="0.9"/>
    <!-- Janela CYD assimetrica (+5.3 mm) -->
    <rect x="{fx(cyd_x0):.1f}" y="{fz(cyd_z1):.1f}" width="{fx(cyd_w):.1f}" height="{fx(cyd_z1 - cyd_z0):.1f}" fill="#0f172a" stroke="#4ade80" stroke-width="2"/>
    <text x="{fx(cyd_x0 + cyd_w/2):.1f}" y="{fz((cyd_z0+cyd_z1)/2 + 3):.1f}" fill="#4ade80" font-size="10.5" text-anchor="middle">CYD 2.8"</text>
    <text x="{fx(cyd_x0 + cyd_w/2):.1f}" y="{fz((cyd_z0+cyd_z1)/2 - 6):.1f}" fill="#86efac" font-size="8.5" text-anchor="middle">58.5x44 (+5.3)</text>
    <!-- Zona Keep-Out >= 22 mm -->
    <rect x="{fx(89.4):.1f}" y="{fz(D.PANEL_Z1 - 4):.1f}" width="{fx(D.NFC_U0 - 89.4):.1f}" height="{fx(D.PANEL_Z1 - D.PANEL_Z0 - 8):.1f}" fill="#334155" fill-opacity="0.35" stroke="#94a3b8" stroke-width="1" stroke-dasharray="2,2"/>
    <text x="{fx((89.4 + D.NFC_U0)/2):.1f}" y="{fz(56):.1f}" fill="#cbd5e1" font-size="8.5" text-anchor="middle">22.6</text>
    <!-- Zona PN532 lisa 1.2 mm -->
    <rect x="{fx(D.NFC_U0):.1f}" y="{fz(nfc_z1):.1f}" width="{fx(D.NFC_POCKET_W):.1f}" height="{fx(nfc_z1 - nfc_z0):.1f}" fill="#0f172a" stroke="#f59e0b" stroke-width="2" stroke-dasharray="5,3"/>
    <text x="{fx(D.NFC_U_CENTER):.1f}" y="{fz((nfc_z0+nfc_z1)/2 + 3):.1f}" fill="#fbbf24" font-size="10.5" text-anchor="middle">NFC</text>
    <text x="{fx(D.NFC_U_CENTER):.1f}" y="{fz((nfc_z0+nfc_z1)/2 - 6):.1f}" fill="#fcd34d" font-size="8.5" text-anchor="middle">1.2 mm liso</text>

    <!-- Cotas Frontal -->
    <line x1="0" y1="{fz(-12):.1f}" x2="{fx(D.BASE_W):.1f}" y2="{fz(-12):.1f}" stroke="#94a3b8" stroke-width="1"/>
    <text x="{fx(D.BASE_W/2):.1f}" y="{fz(-22):.1f}" fill="#e2e8f0" font-size="11.5" text-anchor="middle">{D.BASE_W:.0f} mm (Base) / {D.BASE_W + 2*D.EAR_PROTRUDE:.0f} mm (c/ orelhas)</text>
    <line x1="{fx(D.BASE_W + 18):.1f}" y1="{fz(D.S3_LID_Z1):.1f}" x2="{fx(D.BASE_W + 18):.1f}" y2="{fz(0):.1f}" stroke="#94a3b8" stroke-width="1"/>
    <text x="{fx(D.BASE_W + 24):.1f}" y="{fz(116):.1f}" fill="#e2e8f0" font-size="11.5">{D.S3_LID_Z1:.0f} mm</text>
  </g>

  <!-- ==================== VISTA LATERAL ESQUERDA (Y vs Z) ==================== -->
  <g transform="translate(455, 108)">
    <text x="0" y="-12" fill="#f8fafc" font-size="14" font-weight="bold">VISTA LATERAL (Y vs Z) - ZERO COLISAO</text>

    <!-- Base + Tampa Inferior -->
    <rect x="0" y="{fz(D.COVER_T):.1f}" width="{fy(D.BASE_D):.1f}" height="{fx(D.COVER_T):.1f}" fill="#475569" stroke="#94a3b8" stroke-width="1.2"/>
    <rect x="0" y="{fz(D.BASE_H):.1f}" width="{fy(D.BASE_D):.1f}" height="{fx(D.BASE_H - D.COVER_T):.1f}" fill="#1e293b" stroke="#60a5fa" stroke-width="2"/>
    <text x="{fy(33):.1f}" y="{fz(33):.1f}" fill="#facc15" font-size="10" text-anchor="middle">Berco QR aberto</text>

    <!-- Cunha fechada do Painel (base 100% plana em Z=28.000!) -->
    <polygon points="{fy(D.PANEL_Y0):.1f},{fz(D.PANEL_Z0):.1f} {fy(D.PANEL_Y1):.1f},{fz(D.PANEL_Z0):.1f} {fy(D.PANEL_Y1):.1f},{fz(D.PANEL_Z1):.1f} {fy(D.PANEL_TOP_Y0):.1f},{fz(D.PANEL_Z1):.1f}" fill="#172554" stroke="#38bdf8" stroke-width="2"/>
    <!-- Tampa traseira do painel (Y=120..123) -->
    <rect x="{fy(D.PANEL_Y1):.1f}" y="{fz(D.PANEL_Z1):.1f}" width="{fy(D.COVER_T):.1f}" height="{fx(D.PANEL_Z1 - D.PANEL_Z0):.1f}" fill="#1d4ed8" stroke="#93c5fd" stroke-width="1.2"/>
    <text x="{fy(98):.1f}" y="{fz(52):.1f}" fill="#7dd3fc" font-size="10.5" text-anchor="middle">35 deg</text>
    <text x="{fy(98):.1f}" y="{fz(42):.1f}" fill="#bae6fd" font-size="8.5" text-anchor="middle">Z_min=28.0</text>
    <!-- DS3231 interno -->
    <rect x="{fy(D.RTC_Y0):.1f}" y="{fz(D.RTC_Z1):.1f}" width="{fy(D.RTC_Y1 - D.RTC_Y0):.1f}" height="{fx(D.RTC_Z1 - D.RTC_Z0):.1f}" fill="#065f46" stroke="#34d399" stroke-width="1.2" stroke-dasharray="3,2"/>

    <!-- Pedestal Mastro (Y=124..166, Z=28..60) -->
    <rect x="{fy(D.MAST_Y0):.1f}" y="{fz(D.PEDESTAL_Z1):.1f}" width="{fy(D.MAST_Y1 - D.MAST_Y0):.1f}" height="{fx(D.PEDESTAL_Z1 - D.PEDESTAL_Z0):.1f}" fill="#115e59" stroke="#2dd4bf" stroke-width="1.8"/>
    <text x="{fy(D.MAST_CY):.1f}" y="{fz(44):.1f}" fill="#ccfbf1" font-size="9" text-anchor="middle">Pedestal</text>

    <!-- Braco L + Nervura 45 deg + Cabecote S3 (Z=60..230 -> 170 mm <= 176!) -->
    <rect x="{fy(D.MAST_Y0):.1f}" y="{fz(D.ARM_Z0 + D.ARM_FLANGE_H):.1f}" width="{fy(D.MAST_Y1 - D.MAST_Y0):.1f}" height="{fx(D.ARM_FLANGE_H):.1f}" fill="#134e4a" stroke="#2dd4bf" stroke-width="1.8"/>
    <rect x="{fy(D.COL_Y0):.1f}" y="{fz(D.ARM_BEAM_Z1):.1f}" width="{fy(D.COL_Y1 - D.COL_Y0):.1f}" height="{fx(D.ARM_BEAM_Z1 - D.ARM_Z0 - D.ARM_FLANGE_H):.1f}" fill="#134e4a" stroke="#2dd4bf" stroke-width="2"/>
    <rect x="{fy(D.S3_Y1):.1f}" y="{fz(D.ARM_BEAM_Z1):.1f}" width="{fy(D.COL_Y0 - D.S3_Y1):.1f}" height="{fx(D.ARM_BEAM_Z1 - D.S3_Z0):.1f}" fill="#134e4a" stroke="#2dd4bf" stroke-width="2"/>
    <rect x="{fy(D.S3_Y0):.1f}" y="{fz(D.S3_Z1):.1f}" width="{fy(D.S3_Y1 - D.S3_Y0):.1f}" height="{fx(D.S3_Z1 - D.S3_Z0):.1f}" fill="#0f766e" stroke="#2dd4bf" stroke-width="2"/>
    <polygon points="{fy(D.COL_Y0):.1f},{fz(D.S3_Z0):.1f} {fy(D.COL_Y0):.1f},{fz(166):.1f} {fy(100):.1f},{fz(D.S3_Z0):.1f}" fill="#0d9488" stroke="#2dd4bf" stroke-width="1.5"/>
    <rect x="{fy(D.S3_Y0):.1f}" y="{fz(D.S3_LID_Z1):.1f}" width="{fy(D.S3_Y1 - D.S3_Y0):.1f}" height="{fx(D.COVER_T):.1f}" fill="#14b8a6" stroke="#99f6e4" stroke-width="1"/>
    <text x="{fy(D.QR_CY):.1f}" y="{fz(214):.1f}" fill="#ccfbf1" font-size="10" text-anchor="middle">S3 CAM</text>

    <!-- Trilha de cabeamento (linha vermelha tracejada: Base -> Pedestal -> Mastro -> S3 & Base -> Painel) -->
    <polyline points="{fy(165):.1f},{fz(8):.1f} {fy(D.MAST_CY):.1f},{fz(14):.1f} {fy(D.MAST_CY):.1f},{fz(213):.1f} {fy(D.QR_CY):.1f},{fz(213):.1f}" fill="none" stroke="#f97316" stroke-width="2.2" stroke-dasharray="5,3"/>
    <polyline points="{fy(D.MAST_CY):.1f},{fz(14):.1f} {fy(104):.1f},{fz(14):.1f} {fy(104):.1f},{fz(48):.1f}" fill="none" stroke="#f97316" stroke-width="2.2" stroke-dasharray="5,3"/>
    <line x1="{fy(D.QR_CY):.1f}" y1="{fz(D.Z_LENS_PLANE):.1f}" x2="{fy(D.QR_CY):.1f}" y2="{fz(D.BASE_H):.1f}" stroke="#f87171" stroke-width="1.5" stroke-dasharray="4,4"/>

    <!-- Cotas Lateral -->
    <line x1="0" y1="{fz(-12):.1f}" x2="{fy(D.BASE_D):.1f}" y2="{fz(-12):.1f}" stroke="#94a3b8" stroke-width="1"/>
    <text x="{fy(D.BASE_D/2):.1f}" y="{fz(-22):.1f}" fill="#e2e8f0" font-size="11.5" text-anchor="middle">{D.BASE_D:.0f} mm (Profundidade)</text>
    <line x1="-14" y1="{fz(D.BASE_H):.1f}" x2="-14" y2="{fz(0):.1f}" stroke="#94a3b8" stroke-width="1"/>
    <text x="-18" y="{fz(12):.1f}" fill="#e2e8f0" font-size="10.5" text-anchor="end">{D.BASE_H:.0f}</text>
  </g>

  <!-- ==================== PLANTA SUPERIOR & CABEAMENTO (X vs Y) ==================== -->
  <g transform="translate(860, 108)">
    <text x="0" y="-12" fill="#f8fafc" font-size="14" font-weight="bold">PLANTA SUPERIOR &amp; TRILHAS (X vs Y)</text>

    <!-- Base + Orelhas -->
    <rect x="{fx(-D.EAR_PROTRUDE):.1f}" y="{fy(D.EAR_Y0):.1f}" width="{fx(D.EAR_PROTRUDE):.1f}" height="{fy(D.EAR_Y1 - D.EAR_Y0):.1f}" fill="#475569" stroke="#94a3b8" stroke-width="1.2"/>
    <rect x="{fx(D.BASE_W):.1f}" y="{fy(D.EAR_Y0):.1f}" width="{fx(D.EAR_PROTRUDE):.1f}" height="{fy(D.EAR_Y1 - D.EAR_Y0):.1f}" fill="#475569" stroke="#94a3b8" stroke-width="1.2"/>
    <rect x="0" y="0" width="{fx(D.BASE_W):.1f}" height="{fy(D.BASE_D):.1f}" fill="#1e293b" stroke="#60a5fa" stroke-width="2"/>

    <!-- Berco QR Aberto (frente) + Baia de Lastro 500g sob ele -->
    <rect x="{fx(D.QR_CX - D.QR_TARGET/2):.1f}" y="{fy(D.QR_CY - D.QR_TARGET/2):.1f}" width="{fx(D.QR_TARGET):.1f}" height="{fy(D.QR_TARGET):.1f}" fill="#0f172a" stroke="#facc15" stroke-width="1.5" stroke-dasharray="5,3"/>
    <circle cx="{fx(D.QR_CX):.1f}" cy="{fy(D.QR_CY):.1f}" r="4" fill="#f87171"/>
    <text x="{fx(D.QR_CX):.1f}" y="{fy(D.QR_CY) - 10:.1f}" fill="#fef08a" font-size="10.5" text-anchor="middle">Berco QR</text>
    <text x="{fx(D.QR_CX):.1f}" y="{fy(D.QR_CY) + 18:.1f}" fill="#94a3b8" font-size="9" text-anchor="middle">Lastro 500g sob piso</text>

    <!-- Painel Frontal 35 deg (Y=66..123) -->
    <rect x="0" y="{fy(D.PANEL_Y0):.1f}" width="{fx(D.BASE_W):.1f}" height="{fy(D.PANEL_LID_Y1 - D.PANEL_Y0):.1f}" fill="#172554" stroke="#38bdf8" stroke-width="1.8" fill-opacity="0.75"/>
    <text x="{fx(46):.1f}" y="{fy(84):.1f}" fill="#4ade80" font-size="10" text-anchor="middle">CYD 2.8"</text>
    <text x="{fx(D.NFC_U_CENTER):.1f}" y="{fy(84):.1f}" fill="#fbbf24" font-size="10" text-anchor="middle">PN532 NFC</text>
    <!-- DS3231 interno no painel -->
    <rect x="{fx(D.RTC_X0):.1f}" y="{fy(D.RTC_Y0):.1f}" width="{fx(D.RTC_X1 - D.RTC_X0):.1f}" height="{fy(D.RTC_Y1 - D.RTC_Y0):.1f}" fill="#065f46" stroke="#34d399" stroke-width="1.5"/>
    <text x="{fx((D.RTC_X0+D.RTC_X1)/2):.1f}" y="{fy((D.RTC_Y0+D.RTC_Y1)/2)+3:.1f}" fill="#6ee7b7" font-size="8.5" text-anchor="middle">DS3231</text>

    <!-- Mastro Traseiro-Esquerdo (X=0..42, Y=124..166) -->
    <rect x="{fx(D.MAST_X0):.1f}" y="{fy(D.MAST_Y0):.1f}" width="{fx(D.MAST_X1):.1f}" height="{fy(D.MAST_Y1 - D.MAST_Y0):.1f}" fill="#134e4a" stroke="#2dd4bf" stroke-width="2"/>
    <rect x="{fx(D.MAST_CABLE_X0):.1f}" y="{fy(D.MAST_CABLE_Y0):.1f}" width="{fx(D.MAST_CABLE_X1 - D.MAST_CABLE_X0):.1f}" height="{fy(D.MAST_CABLE_Y1 - D.MAST_CABLE_Y0):.1f}" fill="#0f172a" stroke="#f97316" stroke-width="1.5"/>
    <text x="{fx(D.MAST_CX):.1f}" y="{fy(132):.1f}" fill="#ccfbf1" font-size="9" text-anchor="middle">Mastro</text>

    <!-- Baia de Energia 5V / Mini-UPS (base traseira direita) -->
    <rect x="{fx(52):.1f}" y="{fy(128):.1f}" width="{fx(100):.1f}" height="{fy(32):.1f}" fill="#3b0764" stroke="#c084fc" stroke-width="1.5" stroke-dasharray="4,2"/>
    <text x="{fx(102):.1f}" y="{fy(147):.1f}" fill="#e9d5ff" font-size="9.5" text-anchor="middle">Baia 5V / Mini-UPS</text>
    <!-- Entrada cabo USB-C + prensa-cabo S -->
    <rect x="{fx(D.PWR_CABLE_X0):.1f}" y="{fy(D.BASE_D - 5):.1f}" width="{fx(D.PWR_CABLE_X1 - D.PWR_CABLE_X0):.1f}" height="{fy(5):.1f}" fill="#ef4444"/>
    <text x="{fx(110):.1f}" y="{fy(D.BASE_D + 12):.1f}" fill="#fca5a5" font-size="9.5" text-anchor="middle">5V USB-C (S-clamp)</text>

    <!-- Passagem Base->Painel + Trilhas de Cabos -->
    <rect x="{fx(D.PANEL_CABLE_X0):.1f}" y="{fy(D.PANEL_CABLE_Y0):.1f}" width="{fx(D.PANEL_CABLE_X1 - D.PANEL_CABLE_X0):.1f}" height="{fy(D.PANEL_CABLE_Y1 - D.PANEL_CABLE_Y0):.1f}" fill="#0f172a" stroke="#f97316" stroke-width="1.5"/>
    <!-- Fios 5V/GND/UART (laranja) e I2C interno < 7cm (verde) -->
    <polyline points="{fx(110):.1f},{fy(164):.1f} {fx(102):.1f},{fy(145):.1f} {fx(D.MAST_CX):.1f},{fy(D.MAST_CY):.1f} {fx(30):.1f},{fy(104):.1f}" fill="none" stroke="#f97316" stroke-width="2" stroke-dasharray="4,3"/>
    <polyline points="{fx(46):.1f},{fy(98):.1f} {fx(70):.1f},{fy(111):.1f} {fx(D.NFC_U_CENTER):.1f},{fy(96):.1f}" fill="none" stroke="#4ade80" stroke-width="2"/>

    <!-- Legenda cabos -->
    <line x1="0" y1="{fy(186):.1f}" x2="26" y2="{fy(186):.1f}" stroke="#f97316" stroke-width="2.2" stroke-dasharray="4,3"/>
    <text x="34" y="{fy(188):.1f}" fill="#fdba74" font-size="10">5V/GND/UART (Base-Mastro-CYD)</text>
    <line x1="0" y1="{fy(200):.1f}" x2="26" y2="{fy(200):.1f}" stroke="#4ade80" stroke-width="2.2"/>
    <text x="34" y="{fy(202):.1f}" fill="#86efac" font-size="10">I2C interno &lt; 7 cm (CYD-DS3231-PN532)</text>
  </g>

  <!-- ==================== TABELA DE PECAS E ESPECIFICACOES v2.0 ==================== -->
  <g transform="translate(32, 560)">
    <rect x="0" y="0" width="1176" height="266" fill="#1e293b" stroke="#334155" stroke-width="1.5" rx="6"/>
    <text x="18" y="26" fill="#60a5fa" font-size="13.5" font-weight="bold">LISTA DE PECAS v2.0 (100% MANIFOLD, ZERO SUPORTES, MESA 180x180 mm, PORCAS M3 CATIVAS)</text>
{rows_block}
    <text x="18" y="204" fill="#fbbf24" font-size="11.5">Hardware Lab UnB: 28x parafusos M3x10/12mm + 16x porcas M3 comuns (sem insertos!) + 4x pes silicone O12mm + 500g lastro aco/arruelas</text>
    <text x="18" y="224" fill="#34d399" font-size="11.5">Optica OV2640 VGA (640x480) @ d=175mm: FOV 181x136mm (3.54 px/mm) | QR 20mm=3.37, 25mm=4.21, 30mm=5.05 px/mod | Cone 45 deg O10-&gt;18mm</text>
    <text x="18" y="244" fill="#38bdf8" font-size="11.5">Impressao FDM: PLA/PETG escuro fosco na base | Camada 0.20 mm | 3 perimetros | 20% Gyroid | ZERO suportes em todas as 7 pecas!</text>
  </g>
</svg>
"""
    with open(PATH_SVG, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"OK {os.path.relpath(PATH_SVG, RAIZ)} ({len(svg)} bytes)")


# ===========================================================================
# MAIN
# ===========================================================================

def main():
    os.makedirs(DIR_STL, exist_ok=True)
    # Remove STLs antigos (ex.: 04_tampa_traseira.stl da v0.1)
    for old_stl in glob.glob(os.path.join(DIR_STL, "*.stl")):
        os.remove(old_stl)

    specs = [
        ("01_base_e_berco_qr.stl", construir_base, (0.0, 0.0, 0.0), "Imprimir invertida (Z=28 na mesa PEI)"),
        ("02_painel_frontal_cyd_nfc.stl", construir_painel, (0.0, 0.0, 0.02), "Imprimir de face p/ baixo (35 deg)"),
        ("03_braco_camera_s3.stl", construir_braco, (0.0, 0.0, 0.04), "Imprimir deitado em X=0 (161x170mm)"),
        ("04_pedestal_mastro.stl", construir_pedestal, (0.0, 0.0, 0.02), "Imprimir em pe (porcas M3 cativas)"),
        ("05_tampa_inferior.stl", construir_tampa_inferior, (0.0, 0.0, -0.02), "Imprimir invertida (rebaixos p/ cima)"),
        ("06_tampa_painel.stl", construir_tampa_painel, (0.0, 0.02, 0.02), "Imprimir costas p/ baixo (Y=123)"),
        ("07_tampa_s3.stl", construir_tampa_s3, (0.0, 0.0, 0.06), "Imprimir plana (Z=233 na mesa)"),
    ]

    montado = ManifoldMesh("totem_completo_montado")
    stats = []

    print("=" * 96)
    print("GERANDO MALHAS 3D MANIFOLD DEX0199 v2.0 (PYTHON PURO)")
    print("=" * 96)

    for fname, fn, (ox, oy, oz), note in specs:
        mesh = fn()
        aud = mesh.audit()
        out_path = os.path.join(DIR_STL, fname)
        mesh.save_stl(out_path)
        # Na montagem visual completa, aplica folga microscopica de 0.02 mm entre faces encostadas
        # para que visualizadores/fatiadores nao fundam vertices coincidentes de pecas distintas!
        vmap = [montado.add_vert((v[0] + ox, v[1] + oy, v[2] + oz)) for v in mesh.verts]
        for a, b, c in mesh.tris:
            montado.add_tri_ids(vmap[a], vmap[b], vmap[c])

        vol_cm3 = aud["signed_volume_mm3"] / 1000.0
        mass_g = vol_cm3 * D.PLA_DENSITY_G_CM3 * D.FDM_EFFECTIVE_FILL
        bx0, bx1, by0, by1, bz0, bz1 = aud["bbox"]
        ok = (
            aud["boundary_edges"] == 0
            and aud["non_manifold_edges"] == 0
            and aud["connected_shells"] == 1
            and aud["degenerate_triangles"] == 0
            and aud["signed_volume_mm3"] > 0
        )
        tag = "PASS" if ok else "FAIL"
        print(
            f"[{tag}] {fname:30s} | {aud['triangles']:5d} tris | "
            f"{bx1-bx0:5.1f}x{by1-by0:5.1f}x{bz1-bz0:5.1f} mm | "
            f"bnd={aud['boundary_edges']} nm={aud['non_manifold_edges']} "
            f"sh={aud['connected_shells']} deg={aud['degenerate_triangles']} | ~{mass_g:4.1f}g"
        )
        if not ok:
            raise RuntimeError(f"Falha topologica em {fname}: {aud}")

        stats.append({
            "file": fname,
            "tris": aud["triangles"],
            "bbox": aud["bbox"],
            "mass_g": mass_g,
            "note": note,
        })

    out_montado = os.path.join(DIR_STL, "totem_completo_montado.stl")
    montado.save_stl(out_montado)
    ma = montado.audit()
    bx0, bx1, by0, by1, bz0, bz1 = ma["bbox"]
    print(
        f"[INFO] {'totem_completo_montado.stl':30s} | {ma['triangles']:5d} tris | "
        f"{bx1-bx0:5.1f}x{by1-by0:5.1f}x{bz1-bz0:5.1f} mm | "
        f"massa total PLA ~{sum(s['mass_g'] for s in stats):.1f} g"
    )
    print("=" * 96)

    gerar_svg(stats)


if __name__ == "__main__":
    main()
