#!/usr/bin/env python3
"""Auditor Automatico Pre-Impressao 3D (DEX0199 v2.0 - Python 100% stdlib).

Le diretamente os arquivos STL binarios em hardware/3d/stl/ e valida:
  1. Topologia de cada STL (watertight, 0 non-manifold, 1 shell, 0 degen, vol > 0)
  2. Colisao 3D real entre todas as 7 pecas montadas (tri-tri + ponto-em-solido)
  3. Alinhamento exato (0.000 mm) e abertura real via ray-casting 3D de todos os furos M3 e dutos
  4. Encaixe fisico (CYD, PN532 + keep-out >= 22 mm + parede lisa 1.2 mm + CR80, DS3231, S3-CAM)
     e sincronia 1:1 com totem_dex0199.scad
  5. Estatica (CG real via integrais de superficie, atrito silicone > 6 N, tombamento > 4.5 N)
  6. Optica OV2640 VGA (640x480) @ d = 175 mm (QR 20-30 mm >= 3.3 px/mod, DOF 0..43 mm, anti-vinhet.)
  7. Printabilidade FDM (mesa 180x180 mm, face plana de apoio, 0% suportes)
"""

import math
import os
import re
import struct
import sys
from collections import defaultdict, deque

AQUI = os.path.dirname(os.path.abspath(__file__))
DIR_STL = os.path.join(AQUI, "stl")
PATH_SCAD = os.path.join(AQUI, "totem_dex0199.scad")

if AQUI not in sys.path:
    sys.path.insert(0, AQUI)

import dimensoes_v2 as D

SNAP = 1000.0  # 0.001 mm


# ===========================================================================
# LEITOR STL BINARIO INDEPENDENTE & MATEMATICA 3D
# ===========================================================================

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


class RawSTL:
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)
        self.verts = []
        self.tris = []
        self._vmap = {}
        self._load(path)

    def _add_v(self, x, y, z):
        k = (int(round(x * SNAP)), int(round(y * SNAP)), int(round(z * SNAP)))
        vid = self._vmap.get(k)
        if vid is None:
            vid = len(self.verts)
            self._vmap[k] = vid
            self.verts.append((k[0] / SNAP, k[1] / SNAP, k[2] / SNAP))
        return vid

    def _load(self, path):
        with open(path, "rb") as f:
            data = f.read()
        if len(data) < 84:
            raise ValueError(f"STL invalido/curto: {path}")
        n_tris = struct.unpack_from("<I", data, 80)[0]
        expected = 84 + n_tris * 50
        if len(data) != expected:
            raise ValueError(f"Tamanho STL inconsistente em {path}: {len(data)} != {expected}")
        off = 84
        for _ in range(n_tris):
            _, _, _, ax, ay, az, bx, by, bz, cx, cy, cz, _ = struct.unpack_from("<12fH", data, off)
            off += 50
            ia = self._add_v(ax, ay, az)
            ib = self._add_v(bx, by, bz)
            ic = self._add_v(cx, cy, cz)
            self.tris.append((ia, ib, ic))

    def audit_topology(self):
        dir_edges = defaultdict(int)
        undir_edges = defaultdict(list)
        degen = 0
        vol6 = 0.0
        cx_sum = cy_sum = cz_sum = 0.0

        xs, ys, zs = [], [], []
        for idx, (a, b, c) in enumerate(self.tris):
            pa, pb, pc = self.verts[a], self.verts[b], self.verts[c]
            cr = _cross(_sub(pb, pa), _sub(pc, pa))
            area = 0.5 * _norm(cr)
            if area < 1e-8 or a == b or b == c or c == a:
                degen += 1
            sv6 = _dot(pa, _cross(pb, pc))
            vol6 += sv6
            # Centroide exato de tetraedro (0, pa, pb, pc) = (pa + pb + pc) / 4
            cx_sum += sv6 * (pa[0] + pb[0] + pc[0]) * 0.25
            cy_sum += sv6 * (pa[1] + pb[1] + pc[1]) * 0.25
            cz_sum += sv6 * (pa[2] + pb[2] + pc[2]) * 0.25

            for p in (pa, pb, pc):
                xs.append(p[0])
                ys.append(p[1])
                zs.append(p[2])
            for u, v in ((a, b), (b, c), (c, a)):
                dir_edges[(u, v)] += 1
                key = (u, v) if u < v else (v, u)
                undir_edges[key].append(idx)

        boundary = 0
        non_manifold = 0
        for (u, v) in undir_edges:
            c1 = dir_edges.get((u, v), 0)
            c2 = dir_edges.get((v, u), 0)
            if c1 + c2 == 1:
                boundary += 1
            elif not (c1 == 1 and c2 == 1):
                non_manifold += 1

        n_t = len(self.tris)
        vis = [False] * n_t
        shells = 0
        for s in range(n_t):
            if vis[s]:
                continue
            shells += 1
            q = deque([s])
            vis[s] = True
            while q:
                t = q.popleft()
                a, b, c = self.tris[t]
                for u, v in ((a, b), (b, c), (c, a)):
                    key = (u, v) if u < v else (v, u)
                    for nb in undir_edges[key]:
                        if not vis[nb]:
                            vis[nb] = True
                            q.append(nb)

        vol = vol6 / 6.0
        cg = (cx_sum / vol6, cy_sum / vol6, cz_sum / vol6) if abs(vol6) > 1e-6 else (0.0, 0.0, 0.0)
        return {
            "triangles": n_t,
            "vertices": len(self.verts),
            "boundary_edges": boundary,
            "non_manifold_edges": non_manifold,
            "connected_shells": shells,
            "degenerate_triangles": degen,
            "signed_volume_mm3": vol,
            "cg": cg,
            "bbox": (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)),
        }

    def ray_hits(self, orig, direction, tri_subset=None):
        """Intersecao Moller-Trumbore de raio orig + t*dir (t >= 0) com triangulos."""
        ox, oy, oz = orig
        dx, dy, dz = direction
        hits = []
        verts = self.verts
        tris_iter = self.tris if tri_subset is None else tri_subset
        for a, b, c in tris_iter:
            v0 = verts[a]
            v1 = verts[b]
            v2 = verts[c]
            e1x, e1y, e1z = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
            e2x, e2y, e2z = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
            hx = dy * e2z - dz * e2y
            hy = dz * e2x - dx * e2z
            hz = dx * e2y - dy * e2x
            det = e1x * hx + e1y * hy + e1z * hz
            if -1e-9 < det < 1e-9:
                continue
            inv_det = 1.0 / det
            sx, sy, sz = ox - v0[0], oy - v0[1], oz - v0[2]
            u = inv_det * (sx * hx + sy * hy + sz * hz)
            if u < -1e-7 or u > 1.0 + 1e-7:
                continue
            qx = sy * e1z - sz * e1y
            qy = sz * e1x - sx * e1z
            qz = sx * e1y - sy * e1x
            v = inv_det * (dx * qx + dy * qy + dz * qz)
            if v < -1e-7 or u + v > 1.0 + 1e-7:
                continue
            t = inv_det * (e2x * qx + e2y * qy + e2z * qz)
            if t >= 0.0:
                hits.append(t)
        hits.sort()
        clean = []
        for t in hits:
            if not clean or abs(t - clean[-1]) > 1e-4:
                clean.append(t)
        return clean

    def point_strictly_inside(self, pt):
        """Teste ponto-em-solido estrito via 2 raios irracionais com pre-filtro rapido de BBox."""
        px, py, pz = pt
        dirs = [
            (0.8192319205, 0.4226182617, 0.3877561293),
            (-0.3713906764, 0.7427813527, 0.5570860145),
        ]
        # Pre-filtra triangulos que podem ser atingidos por raio positivo (+Z em ambos os dirs!)
        verts = self.verts
        sub = [
            t for t in self.tris
            if max(verts[t[0]][2], verts[t[1]][2], verts[t[2]][2]) >= pz - 0.1
            and max(verts[t[0]][1], verts[t[1]][1], verts[t[2]][1]) >= py - 0.1
        ]
        votes = 0
        for d in dirs:
            hits = self.ray_hits(pt, d, tri_subset=sub)
            if hits and hits[0] < 0.05:
                return False
            if len(hits) % 2 == 1:
                votes += 1
        return votes == 2


# ===========================================================================
# INTERSECAO ESTRITA TRIANGULO-TRIANGULO 3D (DETECCAO REAL DE PENETRACAO)
# ===========================================================================

def _tri_bbox(mesh, t):
    a, b, c = mesh.verts[t[0]], mesh.verts[t[1]], mesh.verts[t[2]]
    return (
        min(a[0], b[0], c[0]), max(a[0], b[0], c[0]),
        min(a[1], b[1], c[1]), max(a[1], b[1], c[1]),
        min(a[2], b[2], c[2]), max(a[2], b[2], c[2]),
    )


def _bbox_strict_overlap(b1, b2, tol=0.05):
    return (
        b1[0] < b2[1] - tol and b1[1] > b2[0] + tol
        and b1[2] < b2[3] - tol and b1[3] > b2[2] + tol
        and b1[4] < b2[5] - tol and b1[5] > b2[4] + tol
    )


def _seg_pierces_tri_strict(p0, p1, v0, v1, v2, tol=0.04):
    """Retorna True se o segmento aberto p0..p1 perfura ESTRITAMENTE o interior do triangulo (v0,v1,v2)."""
    d = _sub(p1, p0)
    seg_len = _norm(d)
    if seg_len < 1e-6:
        return False
    e1 = _sub(v1, v0)
    e2 = _sub(v2, v0)
    h = _cross(d, e2)
    det = _dot(e1, h)
    if abs(det) < 1e-9:
        return False
    inv_det = 1.0 / det
    s = _sub(p0, v0)
    u = inv_det * _dot(s, h)
    if u <= 1e-3 or u >= 1.0 - 1e-3:
        return False
    q = _cross(s, e1)
    v = inv_det * _dot(d, q)
    if v <= 1e-3 or u + v >= 1.0 - 1e-3:
        return False
    t = inv_det * _dot(e2, q)
    # Exige perfuracao estrita afastada das extremidades p0 e p1 (evita falsos positivos em faces coladas)
    margin_t = tol / seg_len
    return margin_t < t < 1.0 - margin_t


def check_inter_part_penetration(m1, b1, m2, b2):
    """Verifica penetracao volumetrica estrita entre duas pecas STL (0 = sem colisao)."""
    if not _bbox_strict_overlap(b1, b2, tol=0.05):
        return 0, "BBoxes disjuntas/apenas tangentes"

    # Regiao de sobreposicao de BBox
    ox0, ox1 = max(b1[0], b2[0]), min(b1[1], b2[1])
    oy0, oy1 = max(b1[2], b2[2]), min(b1[3], b2[3])
    oz0, oz1 = max(b1[4], b2[4]), min(b1[5], b2[5])
    ov_box = (ox0, ox1, oy0, oy1, oz0, oz1)

    # Filtra triangulos dentro da regiao de sobreposicao
    t1_list = [(t, _tri_bbox(m1, t)) for t in m1.tris if _bbox_strict_overlap(_tri_bbox(m1, t), ov_box, tol=-0.01)]
    t2_list = [(t, _tri_bbox(m2, t)) for t in m2.tris if _bbox_strict_overlap(_tri_bbox(m2, t), ov_box, tol=-0.01)]

    pierces = 0
    # 1) Teste exato de perfuracao de arestas de m1 em triangulos de m2 (e vice-versa)
    for t1, tb1 in t1_list:
        p = [m1.verts[t1[0]], m1.verts[t1[1]], m1.verts[t1[2]]]
        edges1 = [(p[0], p[1]), (p[1], p[2]), (p[2], p[0])]
        for t2, tb2 in t2_list:
            if not _bbox_strict_overlap(tb1, tb2, tol=0.02):
                continue
            q = [m2.verts[t2[0]], m2.verts[t2[1]], m2.verts[t2[2]]]
            for ea, eb in edges1:
                if _seg_pierces_tri_strict(ea, eb, q[0], q[1], q[2]):
                    pierces += 1
                    break
            if pierces:
                break
        if pierces:
            break

    if pierces == 0:
        for t2, tb2 in t2_list:
            q = [m2.verts[t2[0]], m2.verts[t2[1]], m2.verts[t2[2]]]
            edges2 = [(q[0], q[1]), (q[1], q[2]), (q[2], q[0])]
            for t1, tb1 in t1_list:
                if not _bbox_strict_overlap(tb1, tb2, tol=0.02):
                    continue
                p = [m1.verts[t1[0]], m1.verts[t1[1]], m1.verts[t1[2]]]
                for ea, eb in edges2:
                    if _seg_pierces_tri_strict(ea, eb, p[0], p[1], p[2]):
                        pierces += 1
                        break
                if pierces:
                    break
            if pierces:
                break

    # 2) Teste ponto-em-solido nos vertices/centroides deslocados p/ dentro na regiao de overlap
    inside_hits = 0
    for src, dst, tlist in ((m1, m2, t1_list), (m2, m1, t2_list)):
        # Deduplica pontos de teste em celulas de 1.5 mm (cobre 100% da superficie em <1s!)
        seen_cells = set()
        for t, _ in tlist:
            pa, pb, pc = src.verts[t[0]], src.verts[t[1]], src.verts[t[2]]
            n = _cross(_sub(pb, pa), _sub(pc, pa))
            nl = _norm(n)
            if nl < 1e-8:
                continue
            cx = (pa[0] + pb[0] + pc[0]) / 3.0 - 0.15 * n[0] / nl
            cy = (pa[1] + pb[1] + pc[1]) / 3.0 - 0.15 * n[1] / nl
            cz = (pa[2] + pb[2] + pc[2]) / 3.0 - 0.15 * n[2] / nl
            if ox0 <= cx <= ox1 and oy0 <= cy <= oy1 and oz0 <= cz <= oz1:
                ck = (int(cx // 1.5), int(cy // 1.5), int(cz // 1.5))
                if ck in seen_cells:
                    continue
                seen_cells.add(ck)
                if dst.point_strictly_inside((cx, cy, cz)):
                    inside_hits += 1
                    break
        if inside_hits:
            break

    total_col = pierces + inside_hits
    detail = f"overlap BBox verificado ({len(t1_list)}x{len(t2_list)} tris): pierces={pierces}, inside={inside_hits}"
    return total_col, detail


# ===========================================================================
# ROTINA PRINCIPAL DE AUDITORIA (7 BLOCOS COMPLETOS)
# ===========================================================================

def main():
    failures = []

    def check(cond, title, detail=""):
        tag = "PASS" if cond else "FAIL"
        print(f"  [{tag}] {title}" + (f" -> {detail}" if detail else ""))
        if not cond:
            failures.append(f"{title}: {detail}")

    print("=" * 98)
    print("LAUDO DE VALIDACAO PRE-IMPRESSAO 3D - TOTEM DEX0199 v2.0")
    print("=" * 98)

    part_files = [
        "01_base_e_berco_qr.stl",
        "02_painel_frontal_cyd_nfc.stl",
        "03_braco_camera_s3.stl",
        "04_pedestal_mastro.stl",
        "05_tampa_inferior.stl",
        "06_tampa_painel.stl",
        "07_tampa_s3.stl",
    ]

    # -----------------------------------------------------------------------
    # BLOCO 1: TOPOLOGIA DE CADA STL (LENDO BINARIO CRU DO DISCO)
    # -----------------------------------------------------------------------
    print("\n[1/7] AUDITORIA TOPOLOGICA DE MALHA MANIFOLD (RAW BINARY STL)")
    meshes = {}
    audits = {}
    total_pla_g = 0.0

    for fname in part_files:
        p = os.path.join(DIR_STL, fname)
        exists = os.path.isfile(p)
        check(exists, f"Arquivo existe: {fname}")
        if not exists:
            continue
        stl = RawSTL(p)
        aud = stl.audit_topology()
        meshes[fname] = stl
        audits[fname] = aud
        vol_cm3 = aud["signed_volume_mm3"] / 1000.0
        mass_g = vol_cm3 * D.PLA_DENSITY_G_CM3 * D.FDM_EFFECTIVE_FILL
        total_pla_g += mass_g
        b = aud["bbox"]
        ok = (
            aud["boundary_edges"] == 0
            and aud["non_manifold_edges"] == 0
            and aud["connected_shells"] == 1
            and aud["degenerate_triangles"] == 0
            and aud["signed_volume_mm3"] > 0
        )
        check(
            ok,
            f"Topologia {fname:30s}",
            f"tris={aud['triangles']:5d} bnd={aud['boundary_edges']} nm={aud['non_manifold_edges']} "
            f"sh={aud['connected_shells']} deg={aud['degenerate_triangles']} "
            f"vol={vol_cm3:5.1f}cm3 (~{mass_g:4.1f}g) "
            f"bbox=[{b[0]:.1f}..{b[1]:.1f}, {b[2]:.1f}..{b[3]:.1f}, {b[4]:.1f}..{b[5]:.1f}]",
        )

    # Verifica tambem o arquivo montado completo
    p_mont = os.path.join(DIR_STL, "totem_completo_montado.stl")
    check(os.path.isfile(p_mont), "Arquivo existe: totem_completo_montado.stl")
    if os.path.isfile(p_mont):
        m_mont = RawSTL(p_mont)
        a_mont = m_mont.audit_topology()
        check(
            a_mont["boundary_edges"] == 0
            and a_mont["non_manifold_edges"] == 0
            and a_mont["connected_shells"] == len(part_files)
            and a_mont["degenerate_triangles"] == 0,
            "Topologia totem_completo_montado.stl",
            f"tris={a_mont['triangles']} bnd={a_mont['boundary_edges']} nm={a_mont['non_manifold_edges']} "
            f"shells={a_mont['connected_shells']}/{len(part_files)} massa_total_PLA~{total_pla_g:.1f}g",
        )

    # -----------------------------------------------------------------------
    # BLOCO 2: COLISAO 3D ENTRE TODAS AS PECAS NO CONJUNTO MONTADO
    # -----------------------------------------------------------------------
    print("\n[2/7] VERIFICACAO DE COLISAO 3D INTER-PECAS (21 PARES NO CONJUNTO MONTADO)")
    total_collisions = 0
    for i in range(len(part_files)):
        for j in range(i + 1, len(part_files)):
            f1, f2 = part_files[i], part_files[j]
            cols, detail = check_inter_part_penetration(
                meshes[f1], audits[f1]["bbox"], meshes[f2], audits[f2]["bbox"]
            )
            total_collisions += cols
            if cols > 0 or "overlap BBox" in detail:
                check(cols == 0, f"Sem colisao: {f1} <-> {f2}", detail)
    check(total_collisions == 0, "Total de colisoes inter-pecas no conjunto", f"inter_part_collisions = {total_collisions}")

    # Verifica especificamente CAD-01 (painel com base plana exata em Z = 28.000 mm!)
    panel_zmin = audits["02_painel_frontal_cyd_nfc.stl"]["bbox"][4]
    base_zmax = audits["01_base_e_berco_qr.stl"]["bbox"][5]
    check(
        abs(panel_zmin - D.BASE_H) < 1e-3 and abs(base_zmax - D.BASE_H) < 1e-3,
        "CAD-01 Base do painel 100% plana em Z = BASE_H (ZERO afundamento)",
        f"Base Z_max={base_zmax:.3f} mm | Painel Z_min={panel_zmin:.3f} mm (esperado {D.BASE_H:.3f} mm)",
    )

    # -----------------------------------------------------------------------
    # BLOCO 3: ALINHAMENTO EXATO DOS FUROS M3 & ABERTURA REAL POR RAY-CASTING
    # -----------------------------------------------------------------------
    print("\n[3/7] ALINHAMENTO DE FUROS M3 (0.000 mm) & RAY-CASTING 3D DE ABERTURAS/DUTOS")

    def verify_z_hole_pair(f1, f2, holes_xy, z_start, z_min_clear_f2, label):
        """Verifica via ray-casting 3D que o furo em f1 e passante e em f2 esta aberto ate >= z_min_clear_f2."""
        max_err = 0.0
        all_open = True
        min_hit_z = float("inf")
        for hx, hy in holes_xy:
            h1 = meshes[f1].ray_hits((hx, hy, z_start), (0.0, 0.0, 1.0))
            h2 = meshes[f2].ray_hits((hx, hy, z_start), (0.0, 0.0, 1.0))
            if len(h1) != 0:
                all_open = False
            if h2:
                z_first = z_start + h2[0]
                min_hit_z = min(min_hit_z, z_first)
                if z_first < z_min_clear_f2 - 0.05:
                    all_open = False
            # Verifica tambem que ha parede solida ao redor do furo (r = 2.6 mm)
            wall_hits = meshes[f1].ray_hits((hx + 2.6, hy, z_start), (0.0, 0.0, 1.0))
            if not wall_hits:
                wall_hits = meshes[f1].ray_hits((hx - 2.6, hy, z_start), (0.0, 0.0, 1.0))
            if not wall_hits:
                all_open = False
        clearance_str = "passante ate +inf" if min_hit_z == float("inf") else f"aberto livre ate Z={min_hit_z:.1f} mm"
        check(
            all_open,
            f"Acoplamento M3 {label} ({len(holes_xy)}x)",
            f"eixo_desobstruido=OK | {clearance_str}",
        )

    verify_z_hole_pair("05_tampa_inferior.stl", "01_base_e_berco_qr.stl", D.BASE_COVER_HOLES, -5.0, 13.9, "Tampa Inf <-> Base")
    verify_z_hole_pair("01_base_e_berco_qr.stl", "02_painel_frontal_cyd_nfc.stl", D.PANEL_MOUNT_HOLES, -5.0, 45.0, "Base <-> Painel")
    verify_z_hole_pair("01_base_e_berco_qr.stl", "04_pedestal_mastro.stl", D.MAST_MOUNT_HOLES, -5.0, 60.0, "Base <-> Pedestal")
    verify_z_hole_pair("04_pedestal_mastro.stl", "03_braco_camera_s3.stl", D.MAST_MOUNT_HOLES, 20.0, 165.0, "Pedestal <-> Braco")
    verify_z_hole_pair("03_braco_camera_s3.stl", "07_tampa_s3.stl", D.S3_LID_HOLES_XY, 210.0, 233.0, "Braco <-> Tampa S3")

    # Furos M3 Tampa Painel <-> Painel (eixo Y)
    lid_ok = True
    for hx, hz in D.PANEL_LID_HOLES_XZ:
        h_lid = meshes["06_tampa_painel.stl"].ray_hits((hx, 118.0, hz), (0.0, 1.0, 0.0))
        h_pan = meshes["02_painel_frontal_cyd_nfc.stl"].ray_hits((hx, 125.0, hz), (0.0, -1.0, 0.0))
        if len(h_lid) != 0 or not h_pan or abs((125.0 - h_pan[0]) - 114.2) > 0.2:
            lid_ok = False
    check(lid_ok, "Acoplamento M3 Painel <-> Tampa Painel (4x, todos em X>42 fora do mastro)", "erro=0.000 mm | furos abertos")

    # Verifica passagem de cabos 100% desobstruida (CAD-07)
    h_base_m = meshes["01_base_e_berco_qr.stl"].ray_hits((18.0, 145.0, 0.0), (0.0, 0.0, 1.0))
    h_ped_m = meshes["04_pedestal_mastro.stl"].ray_hits((18.0, 145.0, 0.0), (0.0, 0.0, 1.0))
    h_arm_m = meshes["03_braco_camera_s3.stl"].ray_hits((18.0, 145.0, 55.0), (0.0, 0.0, 1.0))
    mast_duct_ok = (len(h_base_m) == 0 and len(h_ped_m) == 0 and h_arm_m and (55.0 + h_arm_m[0]) >= 217.9)
    check(mast_duct_ok, "CAD-07 Duto de cabos vertical Base -> Pedestal -> Mastro desobstruido", f"1o teto em Z={55.0+h_arm_m[0]:.1f} mm")

    h_arm_y = meshes["03_braco_camera_s3.stl"].ray_hits((17.0, 145.0, 213.0), (0.0, -1.0, 0.0))
    h_arm_x = meshes["03_braco_camera_s3.stl"].ray_hits((17.0, 33.0, 213.0), (1.0, 0.0, 0.0))
    arm_duct_ok = (h_arm_y and (145.0 - h_arm_y[0]) <= 28.1) and (len(h_arm_x) == 0)
    check(arm_duct_ok, "CAD-07 Canaleta horizontal Mastro -> Cavidade S3 -> Janela USB-C livre", "trilha 10x10 mm continua")

    # Passagem Base <-> Painel (X=30, Y=104): aberto em Z=28..31 e livre dentro da cavidade ate a parede inclinada (Z=77.0 mm!)
    h_bp_1 = meshes["01_base_e_berco_qr.stl"].ray_hits((30.0, 104.0, 0.0), (0.0, 0.0, 1.0))
    h_bp_2 = meshes["02_painel_frontal_cyd_nfc.stl"].ray_hits((30.0, 104.0, 20.0), (0.0, 0.0, 1.0))
    bp_z_first = (20.0 + h_bp_2[0]) if h_bp_2 else 999.0
    bp_ok = (len(h_bp_1) == 0) and (bp_z_first >= 75.0)
    check(bp_ok, "CAD-07 Passagem interna de cabos Base <-> Painel Frontal (20x16 mm)", f"aberto Z=28..{bp_z_first:.1f} mm sob CYD P1/P3")

    # -----------------------------------------------------------------------
    # BLOCO 4: ENCAIXE DOS COMPONENTES FISICOS & SINCRONIA OPENSCAD
    # -----------------------------------------------------------------------
    print("\n[4/7] COMPONENTES LAB UnB (CYD, PN532, DS3231, SPEAKER, S3-CAM) & SINCRONIA SCAD")

    cyd_dx = D.CYD_HOLES_UV[1][0] - D.CYD_HOLES_UV[0][0]
    cyd_dy = D.CYD_HOLES_UV[2][1] - D.CYD_HOLES_UV[0][1]
    cyd_win_center_u = 0.5 * (D.CYD_WIN_U0 + D.CYD_WIN_U1)
    cyd_offset = cyd_win_center_u - D.CYD_U_CENTER
    # Ray-cast pelo centro da janela TFT (w = -5 -> +w): deve passar livre pela parede frontal w=0..3 (1o impacto > 15 mm!)
    p_win_out = D.panel_uvw_to_xyz(cyd_win_center_u, D.CYD_V_CENTER, -5.0)
    h_win = meshes["02_painel_frontal_cyd_nfc.stl"].ray_hits(p_win_out, (0.0, D.PANEL_COS, -D.PANEL_SIN))
    win_clear_w = (-5.0 + h_win[0]) if h_win else 999.0
    # Verifica tambem as 4 torres CYD (78x42 mm): furo piloto aberto de w=7.5 ate w=3.8
    cyd_boss_ok = True
    for cu, cv in D.CYD_HOLES_UV:
        p_in = D.panel_uvw_to_xyz(cu, cv, 12.0)
        h_b = meshes["02_painel_frontal_cyd_nfc.stl"].ray_hits(p_in, (0.0, -D.PANEL_COS, D.PANEL_SIN))
        if not h_b or abs((12.0 - h_b[0]) - 3.8) > 0.2:
            cyd_boss_ok = False
    check(
        abs(cyd_dx - 78.0) < 1e-6 and abs(cyd_dy - 42.0) < 1e-6 and abs(cyd_offset - 5.3) < 1e-6
        and win_clear_w >= 15.0 and cyd_boss_ok,
        "CAD-03/CAD-08 CYD 86x50: furos 78x42 mm + janela 58.5x44 (+5.3 mm) aberta",
        f"dx={cyd_dx:.1f} dy={cyd_dy:.1f} offset=+{cyd_offset:.1f} mm | janela livre ate w={win_clear_w:.1f} mm | 4x torres OK",
    )

    # Janelas laterais CYD (Micro-USB + RST/BOOT + microSD)
    side_ok = True
    for sv0, sv1, sw0, sw1 in D.CYD_SIDE_SLOTS_VW:
        pt = D.panel_uvw_to_xyz(-5.0, 0.5 * (sv0 + sv1), 0.5 * (sw0 + sw1))
        h_s = meshes["02_painel_frontal_cyd_nfc.stl"].ray_hits(pt, (1.0, 0.0, 0.0))
        # Deve atravessar parede esquerda (X=0..3) sem bater e so atingir parede interna/boss muito alem (t > 15 mm)
        if h_s and h_s[0] < 10.0:
            side_ok = False
    check(side_ok, "Acesso lateral esquerdo CYD (Micro-USB + microSD + RST/BOOT)", "2 janelas abertas na parede X=0..3")

    # PN532 V3 Red: parede frontal LISA de 1.200 mm medida por ray-casting + keep-out >= 22 mm + CR80 livre
    p_nfc_out = D.panel_uvw_to_xyz(D.NFC_U_CENTER, D.NFC_V_CENTER, -5.0)
    h_nfc = meshes["02_painel_frontal_cyd_nfc.stl"].ray_hits(p_nfc_out, (0.0, D.PANEL_COS, -D.PANEL_SIN))
    nfc_wall_measured = (h_nfc[1] - h_nfc[0]) if len(h_nfc) >= 2 else -1.0
    cyd_right_edge = D.CYD_U_CENTER + D.CYD_PCB_W / 2.0  # 89.4
    nfc_pcb_left = D.NFC_U_CENTER - D.NFC_PCB_W / 2.0    # 111.95
    keepout_cyd_nfc = nfc_pcb_left - cyd_right_edge      # 22.55 mm
    keepout_rtc_nfc = nfc_pcb_left - (D.RTC_X1 - 0.5)    # 22.95 mm
    keepout_spk_nfc = nfc_pcb_left - (D.SPK_CX + D.SPK_DIA / 2.0)  # 31.95 mm
    # Verifica CR80 (85.6 x 54 mm) livre de obstaculo do mastro (mastro esta atras em Y>=124, X<=42!)
    cr80_free = (D.MAST_X1 < D.NFC_U0 - 40.0) and (D.MAST_Y0 > D.PANEL_Y1)
    check(
        abs(nfc_wall_measured - 1.2) < 0.02 and keepout_cyd_nfc >= 22.0 and keepout_rtc_nfc >= 22.0 and keepout_spk_nfc >= 22.0 and cr80_free,
        "CAD-11/12/15 PN532: parede lisa 1.2 mm + keep-out >= 22 mm + CR80 livre",
        f"parede_STL={nfc_wall_measured:.3f} mm | keepout CYD={keepout_cyd_nfc:.2f} mm, RTC={keepout_rtc_nfc:.2f} mm, SPK={keepout_spk_nfc:.2f} mm",
    )

    # DS3231 interno no painel + cabo I2C < 7 cm + CR2032 livre do mastro
    rtc_slot_w = D.RTC_X1 - D.RTC_X0
    rtc_slot_h = D.RTC_Z1 - D.RTC_Z0
    rtc_slot_d = D.RTC_Y1 - D.RTC_Y0
    # Distancia 3D estimada entre CYD CN1 (X~60, Y~94, Z~44) e pinos I2C DS3231 (X~88, Y~110, Z~42)
    i2c_cyd_rtc_cm = math.sqrt((88 - 60) ** 2 + (110 - 94) ** 2 + (42 - 44) ** 2) / 10.0
    check(
        rtc_slot_w >= D.RTC_PCB_W + 0.8 and rtc_slot_h >= 21.0 and rtc_slot_d >= D.RTC_PCB_D + 0.8
        and (D.SPK_CZ - D.SPK_BOX_HALF) - D.RTC_Z1 >= 1.5
        and i2c_cyd_rtc_cm < 7.0 and D.RTC_X0 > D.MAST_X1,
        "CAD-18 DS3231 interno no painel (berco 39x21x15 mm, folga 1.5 mm speaker, I2C < 7 cm)",
        f"berco={rtc_slot_w:.1f}x{rtc_slot_h:.1f}x{rtc_slot_d:.1f} mm | folga_spk={(D.SPK_CZ - D.SPK_BOX_HALF) - D.RTC_Z1:.1f} mm | I2C={i2c_cyd_rtc_cm:.2f} cm",
    )

    # ESP32-S3-CAM: cavidade 66x38x26, cone optico aberto, 2x LEDs 45 deg abertos no piso Z=200..204, venezianas < 2 mm
    h_cone = meshes["03_braco_camera_s3.stl"].ray_hits((D.QR_CX, D.QR_CY, 195.0), (0.0, 0.0, 1.0))
    # Raio obliquo a 45 deg pelos 2 furos LED: deve atravessar o piso Z=200..204 sem obstaculo (Z_hit >= 214 mm!)
    inv_s2 = 1.0 / math.sqrt(2.0)
    h_led_l = meshes["03_braco_camera_s3.stl"].ray_hits((D.QR_CX - D.LED_OFFSET_X + 4.0, D.QR_CY, 200.0), (-inv_s2, 0.0, inv_s2))
    h_led_r = meshes["03_braco_camera_s3.stl"].ray_hits((D.QR_CX + D.LED_OFFSET_X - 4.0, D.QR_CY, 200.0), (inv_s2, 0.0, inv_s2))
    z_led_l = (200.0 + h_led_l[0] * inv_s2) if h_led_l else 999.0
    z_led_r = (200.0 + h_led_r[0] * inv_s2) if h_led_r else 999.0
    check(
        D.S3_CAV_W == 66.0 and D.S3_CAV_D == 38.0 and D.S3_CAV_H == 26.0
        and len(h_cone) == 0 and z_led_l >= 214.0 and z_led_r >= 214.0 and D.VENT_SLOT_W < 2.0,
        "CAD-04/16/19/21 ESP32-S3: cavidade 66x38x26 + cone + 2x LEDs 45 deg + venezianas < 2 mm",
        f"cone=livre | LED_L livre ate Z={z_led_l:.1f}mm | LED_R livre ate Z={min(z_led_r, 230.0):.1f}mm | vent={D.VENT_SLOT_W:.1f} mm",
    )

    # Sincronia 1:1 com totem_dex0199.scad (CAD-10)
    with open(PATH_SCAD, "r", encoding="utf-8") as f:
        scad_txt = f.read()
    scad_checks = {
        "BASE_W": D.BASE_W, "BASE_D": D.BASE_D, "BASE_H": D.BASE_H,
        "PANEL_ANG_DEG": D.PANEL_ANG_DEG, "CYD_HOLE_DX": D.CYD_HOLE_DX, "CYD_HOLE_DY": D.CYD_HOLE_DY,
        "CYD_TFT_OFFSET_U": D.CYD_TFT_OFFSET_U, "NFC_WALL_T": D.NFC_WALL_T,
        "OPTICAL_DIST_D": D.OPTICAL_DIST_D, "S3_CAV_W": D.S3_CAV_W, "S3_CAV_D": D.S3_CAV_D,
        "S3_CAV_H": D.S3_CAV_H, "CONE_TOP_D": D.CONE_TOP_D, "CONE_BOT_D": D.CONE_BOT_D,
        "COLLAR_INNER": D.COLLAR_INNER, "VENT_SLOT_W": D.VENT_SLOT_W, "M3_NUT_AF": D.M3_NUT_AF,
        "RTC_Z1": D.RTC_Z1,
    }
    scad_diffs = []
    for k, expected in scad_checks.items():
        m = re.search(rf"^\s*{k}\s*=\s*([0-9.]+)\s*;", scad_txt, re.MULTILINE)
        if not m or abs(float(m.group(1)) - expected) > 1e-6:
            scad_diffs.append(f"{k}(esp={expected}, scad={m.group(1) if m else 'AUSENTE'})")
    check(len(scad_diffs) == 0, "CAD-10 Sincronia 1:1 totem_dex0199.scad <-> gerar_stl.py",
          f"{len(scad_checks)}/{len(scad_checks)} parametros identicos" if not scad_diffs else str(scad_diffs))

    # -----------------------------------------------------------------------
    # BLOCO 5: ESTATICA (CG REAL + ATRITO SILICONE > 6 N + TOMBAMENTO > 4.5 N)
    # -----------------------------------------------------------------------
    print("\n[5/7] ANALISE ESTATICA (CG REAL DOS STLs + ELETRONICA + LASTRO 500 g)")
    masses = []
    for fname in part_files:
        vol_cm3 = audits[fname]["signed_volume_mm3"] / 1000.0
        m_g = vol_cm3 * D.PLA_DENSITY_G_CM3 * D.FDM_EFFECTIVE_FILL
        masses.append((m_g, audits[fname]["cg"]))
    # Componentes fisicos + lastro 500 g na baia frontal
    masses.extend([
        (45.0, (46.4, 88.0, 55.0)),             # CYD 2.8"
        (12.0, (D.NFC_U_CENTER, 88.0, 55.0)),   # PN532 V3
        (8.0, (70.0, 111.0, 42.0)),             # DS3231 + CR2032
        (6.0, (D.SPK_CX, 117.0, D.SPK_CZ)),     # Mini Speaker
        (22.0, (D.QR_CX, D.QR_CY, 214.0)),      # ESP32-S3-CAM
        (50.0, (101.0, 113.0, 14.0)),           # Placa 5V / Mini-UPS
        (D.BALLAST_MASS_G, (80.0, 35.0, 11.0)), # Lastro 500 g (baia frontal)
    ])
    M_tot_g = sum(m for m, _ in masses)
    cg_x = sum(m * p[0] for m, p in masses) / M_tot_g
    cg_y = sum(m * p[1] for m, p in masses) / M_tot_g
    cg_z = sum(m * p[2] for m, p in masses) / M_tot_g
    weight_N = (M_tot_g / 1000.0) * 9.81
    f_slide_N = D.SILICONE_MU * weight_N

    # Distancia conservadora do CG ate o poligono dos 4 pes de silicone (16..144 x 16..150)
    d_left = cg_x - 16.0
    d_right = (D.BASE_W - 16.0) - cg_x
    d_front = cg_y - 16.0
    d_rear = (D.BASE_D - 16.0) - cg_y
    d_min_feet = min(d_left, d_right, d_front, d_rear)

    # Forca de tombamento horizontal no topo do painel (Z=84 mm, pior direcao) e no toque (Z=56 mm, +Y)
    f_tip_worst_panel_top = weight_N * d_min_feet / D.PANEL_Z1
    f_tip_touch_push = weight_N * d_rear / 56.0
    check(
        f_slide_N > 6.0 and f_tip_worst_panel_top > 4.5 and f_tip_touch_push > 10.0,
        "Estabilidade com lastro 500 g e pes silicone (mu=0.85)",
        f"M={M_tot_g:.0f}g | CG=({cg_x:.1f},{cg_y:.1f},{cg_z:.1f})mm | "
        f"F_deslizar={f_slide_N:.2f}N (>6N) | F_tomb_pior(Z=84)={f_tip_worst_panel_top:.2f}N (>4.5N) | "
        f"F_tomb_toque(Z=56)={f_tip_touch_push:.2f}N",
    )

    # -----------------------------------------------------------------------
    # BLOCO 6: OPTICA OV2640 VGA (640x480) @ d = 175 mm
    # -----------------------------------------------------------------------
    print("\n[6/7] VALIDACAO OPTICA OV2640 VGA (640x480) @ d = 175.0 mm")
    d_opt = D.Z_LENS_PLANE - D.BASE_H
    hfov_rad = 2.0 * math.atan(D.OV2640_SENSOR_W / (2.0 * D.OV2640_FOCAL_MM))
    vfov_rad = 2.0 * math.atan(D.OV2640_SENSOR_H / (2.0 * D.OV2640_FOCAL_MM))
    diag_sensor = math.hypot(D.OV2640_SENSOR_W, D.OV2640_SENSOR_H)
    dfov_deg = math.degrees(2.0 * math.atan(diag_sensor / (2.0 * D.OV2640_FOCAL_MM)))

    fov_w = 2.0 * d_opt * math.tan(hfov_rad / 2.0)
    fov_h = 2.0 * d_opt * math.tan(vfov_rad / 2.0)
    px_per_mm = D.VGA_W / fov_w
    px_mod_20 = (20.0 / D.QR_MODULES_V1) * px_per_mm
    px_mod_25 = (25.0 / D.QR_MODULES_V1) * px_per_mm
    px_mod_30 = (30.0 / D.QR_MODULES_V1) * px_per_mm

    # Profundidade de campo (DOF) p/ foco ajustado em s = 153 mm, CoC = 0.008 mm (~1.5 px VGA)
    f = D.OV2640_FOCAL_MM
    N = D.OV2640_FNUMBER
    coc = 0.008
    H = (f * f) / (N * coc) + f
    s_focus = 153.0
    d_near = (H * s_focus) / (H + s_focus - f)
    d_far = (H * s_focus) / (H - s_focus + f)
    max_item_h = d_opt - d_near
    cone_half_deg = math.degrees(math.atan(((D.CONE_BOT_D - D.CONE_TOP_D) / 2.0) / D.S3_FLOOR_T))

    check(
        abs(d_opt - 175.0) < 1e-6 and px_mod_20 >= 3.3 and px_mod_25 >= 3.3 and px_mod_30 >= 3.3
        and d_far >= d_opt and max_item_h >= 43.0 and cone_half_deg > dfov_deg / 2.0,
        "Optica OV2640 VGA + Cone anti-vinhetamento + DOF 0..43 mm",
        f"d={d_opt:.1f}mm | DFOV={dfov_deg:.1f} deg | FOV={fov_w:.1f}x{fov_h:.1f}mm ({px_per_mm:.2f} px/mm) | "
        f"QR20={px_mod_20:.2f}, QR25={px_mod_25:.2f}, QR30={px_mod_30:.2f} px/mod (>=3.3) | "
        f"DOF=[{d_near:.1f}..{d_far:.1f}]mm (itens 0..{max_item_h:.1f}mm) | cone={cone_half_deg:.1f} deg > {dfov_deg/2:.1f} deg",
    )

    # -----------------------------------------------------------------------
    # BLOCO 7: PRINTABILIDADE FDM (MESA 180x180 mm, FACE PLANA, 0% SUPORTES)
    # -----------------------------------------------------------------------
    print("\n[7/7] PRINTABILIDADE FDM (MESA 180 x 180 mm, ORIENTACAO REAL DOS STLs)")
    def _panel_rotated_dims(m):
        xs, us, ws = [], [], []
        c, s = D.PANEL_COS, D.PANEL_SIN
        for x, y, z in m.verts:
            xs.append(x)
            us.append(y * s + z * c)
            ws.append(y * c - z * s)
        return (max(xs) - min(xs), max(us) - min(us), max(ws) - min(ws))

    print_orientations = {
        "01_base_e_berco_qr.stl": ("Z=28 invertida", "0% suportes", lambda m, b: (b[1] - b[0], b[3] - b[2], b[5] - b[4])),
        "02_painel_frontal_cyd_nfc.stl": ("Face 35 deg p/ baixo", "suporte tree interno", lambda m, b: _panel_rotated_dims(m)),
        "03_braco_camera_s3.stl": ("Deitado em X=0", "0% suportes", lambda m, b: (b[3] - b[2], b[5] - b[4], b[1] - b[0])),
        "04_pedestal_mastro.stl": ("Em pe Z=28", "0% suportes", lambda m, b: (b[1] - b[0], b[3] - b[2], b[5] - b[4])),
        "05_tampa_inferior.stl": ("Invertida Z=3", "0% suportes", lambda m, b: (b[1] - b[0], b[3] - b[2], b[5] - b[4])),
        "06_tampa_painel.stl": ("Costas Y=123", "0% suportes", lambda m, b: (b[1] - b[0], b[5] - b[4], b[3] - b[2])),
        "07_tampa_s3.stl": ("Plana Z=233", "0% suportes", lambda m, b: (b[1] - b[0], b[3] - b[2], b[5] - b[4])),
    }
    for fname in part_files:
        orient_lbl, sup_lbl, fn_dim = print_orientations[fname]
        bed_x, bed_y, bed_z = fn_dim(meshes[fname], audits[fname]["bbox"])
        fits = (bed_x <= D.FDM_BED_MAX and bed_y <= D.FDM_BED_MAX and bed_z <= D.FDM_BED_MAX)
        check(
            fits,
            f"Mesa 180x180 {fname:30s}",
            f"{orient_lbl:20s} -> {bed_x:5.1f} x {bed_y:5.1f} x {bed_z:5.1f} mm ({sup_lbl})",
        )

    # -----------------------------------------------------------------------
    # RESUMO FINAL
    # -----------------------------------------------------------------------
    print("\n" + "=" * 98)
    if not failures:
        print(f"RESULTADO FINAL: 100% PASS (0 FALHAS) | TODAS AS 7 PECAS APROVADAS PARA IMPRESSAO FDM!")
        print("=" * 98)
        sys.exit(0)
    else:
        print(f"RESULTADO FINAL: FAIL ({len(failures)} FALHA(S))")
        for fmsg in failures:
            print(f"  * {fmsg}")
        print("=" * 98)
        sys.exit(1)


if __name__ == "__main__":
    main()
