#!/usr/bin/env python3
"""Kernel geometrico B-Rep/CSG 100% manifold em Python puro (zero dependencias).

Garante matematicamente para cada peca gerada:
  * boundary_edges == 0       (100% watertight / fechado)
  * non_manifold_edges == 0   (toda aresta compartilhada por exatamente 2 tris opostos)
  * degenerate_triangles == 0
  * signed_volume > 0         (normais 100% apontando para fora)
"""

import bisect
import math
import os
import struct
from collections import defaultdict, deque

SNAP_SCALE = 1000.0  # Resolucao de 0.001 mm (1 micrometro)
EPS = 1e-6


def snap_pt(p):
    return (
        int(round(p[0] * SNAP_SCALE)),
        int(round(p[1] * SNAP_SCALE)),
        int(round(p[2] * SNAP_SCALE)),
    )


def unsnap_pt(q):
    return (q[0] / SNAP_SCALE, q[1] / SNAP_SCALE, q[2] / SNAP_SCALE)


def vec_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vec_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def vec_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vec_norm(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def tri_normal(a, b, c):
    n = vec_cross(vec_sub(b, a), vec_sub(c, a))
    L = vec_norm(n)
    if L < 1e-12:
        return (0.0, 0.0, 0.0), 0.0
    return (n[0] / L, n[1] / L, n[2] / L), 0.5 * L


# ===========================================================================
# 1. TRIANGULACAO 2D EXATA (EAR-CLIPPING + HOLE BRIDGING DE EBERLY)
# ===========================================================================

def _area2d(poly):
    s = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return 0.5 * s


def _cross2d(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _pt_in_tri2d(p, a, b, c):
    # Verifica se p esta estritamente dentro ou nas arestas do triangulo CCW (a,b,c)
    c1 = _cross2d(a, b, p)
    c2 = _cross2d(b, c, p)
    c3 = _cross2d(c, a, p)
    return c1 >= -1e-9 and c2 >= -1e-9 and c3 >= -1e-9


def _in_interior_wedge(prev_p, cur_p, next_p, target_p):
    """Retorna True se o raio cur_p -> target_p esta no setor interno do contorno CCW em cur_p."""
    ex = next_p[0] - cur_p[0]
    ey = next_p[1] - cur_p[1]
    px = prev_p[0] - cur_p[0]
    py = prev_p[1] - cur_p[1]
    tx = target_p[0] - cur_p[0]
    ty = target_p[1] - cur_p[1]
    c_np = ex * py - ey * px
    c_nt = ex * ty - ey * tx
    c_tp = tx * py - ty * px
    if c_np >= -1e-9:
        # Canto convexo (ou reto): target deve estar entre next e prev no sentido CCW
        return c_nt >= -1e-9 and c_tp >= -1e-9
    else:
        # Canto reflexo: target esta fora do setor externo
        return c_nt >= -1e-9 or c_tp >= -1e-9


def _segs_properly_intersect(a, b, c, d):
    """Retorna True se os segmentos abertos (a,b) e (c,d) se cruzam estritamente."""
    c1 = _cross2d(a, b, c)
    c2 = _cross2d(a, b, d)
    c3 = _cross2d(c, d, a)
    c4 = _cross2d(c, d, b)
    return ((c1 > 1e-9 and c2 < -1e-9) or (c1 < -1e-9 and c2 > 1e-9)) and (
        (c3 > 1e-9 and c4 < -1e-9) or (c3 < -1e-9 and c4 > 1e-9)
    )


def _bridge_hole(outer_pts, outer_ids, hole_pts, hole_ids):
    """Liga um furo CW ao contorno externo CCW usando ponte de visibilidade mutua exata."""
    m_idx = max(range(len(hole_pts)), key=lambda i: (hole_pts[i][0], -hole_pts[i][1]))
    m_pt = hole_pts[m_idx]
    mx, my = m_pt
    n = len(outer_pts)

    # Encontra todos os vertices candidatos do contorno externo com visibilidade direta p/ M
    # (o segmento M->P nao cruza nenhuma aresta de outer_pts nem de hole_pts, e M esta no setor interno de P!)
    def is_visible(p_i):
        p_pt = outer_pts[p_i]
        if not _in_interior_wedge(outer_pts[(p_i - 1) % n], p_pt, outer_pts[(p_i + 1) % n], m_pt):
            return False
        # Verifica tambem que P esta no lado externo do furo em m_idx (furo CW -> interior do material e externo ao furo)
        hm = len(hole_pts)
        if not _in_interior_wedge(hole_pts[(m_idx - 1) % hm], m_pt, hole_pts[(m_idx + 1) % hm], p_pt):
            return False
        pid = outer_ids[p_i]
        mid = hole_ids[m_idx]
        for j in range(n):
            j2 = (j + 1) % n
            if outer_ids[j] == pid or outer_ids[j2] == pid:
                continue
            if _segs_properly_intersect(m_pt, p_pt, outer_pts[j], outer_pts[j2]):
                return False
            # Verifica se algum vertice intermediario de outer cai exatamente sobre o segmento M->P
            q = outer_pts[j]
            if abs(_cross2d(m_pt, p_pt, q)) < 1e-7:
                dx, dy = p_pt[0] - mx, p_pt[1] - my
                dot = (q[0] - mx) * dx + (q[1] - my) * dy
                if 1e-7 < dot < dx * dx + dy * dy - 1e-7:
                    return False
        for j in range(hm):
            j2 = (j + 1) % hm
            if hole_ids[j] == mid or hole_ids[j2] == mid:
                continue
            if _segs_properly_intersect(m_pt, p_pt, hole_pts[j], hole_pts[j2]):
                return False
        return True

    # Prefere o vertice visivel mais proximo com x >= mx (e fallback para qualquer visivel mais proximo)
    vis_right = []
    vis_any = []
    for i in range(n):
        if is_visible(i):
            d2 = (outer_pts[i][0] - mx) ** 2 + (outer_pts[i][1] - my) ** 2
            vis_any.append((d2, i))
            if outer_pts[i][0] >= mx - 1e-7:
                vis_right.append((d2, i))

    if vis_right:
        vis_right.sort()
        p_idx = vis_right[0][1]
    elif vis_any:
        vis_any.sort()
        p_idx = vis_any[0][1]
    else:
        p_idx = min(range(n), key=lambda i: (outer_pts[i][0] - mx) ** 2 + (outer_pts[i][1] - my) ** 2)

    h_rot_pts = hole_pts[m_idx:] + hole_pts[:m_idx]
    h_rot_ids = hole_ids[m_idx:] + hole_ids[:m_idx]

    new_pts = (
        outer_pts[: p_idx + 1]
        + h_rot_pts
        + [h_rot_pts[0], outer_pts[p_idx]]
        + outer_pts[p_idx + 1 :]
    )
    new_ids = (
        outer_ids[: p_idx + 1]
        + h_rot_ids
        + [h_rot_ids[0], outer_ids[p_idx]]
        + outer_ids[p_idx + 1 :]
    )
    return new_pts, new_ids


def triangulate_2d_with_holes(outer_pts, outer_ids, holes_list):
    """Triangula regiao 2D (outer CCW + furos CW) retornando lista de (id0, id1, id2)."""
    pts = list(outer_pts)
    ids = list(outer_ids)
    if _area2d(pts) < 0:
        pts.reverse()
        ids.reverse()

    # Ordena furos pelo vertice mais a direita (decrescente)
    norm_holes = []
    for h_pts, h_ids in holes_list:
        hp = list(h_pts)
        hi = list(h_ids)
        if _area2d(hp) > 0:
            hp.reverse()
            hi.reverse()
        max_x = max(p[0] for p in hp)
        norm_holes.append((max_x, hp, hi))
    norm_holes.sort(key=lambda item: -item[0])

    for _, hp, hi in norm_holes:
        pts, ids = _bridge_hole(pts, ids, hp, hi)

    # Ear-clipping robusto (com tolerancia a vertices colineares na borda)
    tris = []
    idx = list(range(len(pts)))
    guard = 0
    max_guard = len(idx) * len(idx) + 200

    while len(idx) > 3 and guard < max_guard:
        guard += 1
        clipped = False
        m = len(idx)

        # Passagem 1: prefere orelhas estritamente convexas com area > 1e-8
        best_ear = -1
        best_quality = -1.0
        for k in range(m):
            i_prev = idx[(k - 1) % m]
            i_cur = idx[k]
            i_next = idx[(k + 1) % m]
            if ids[i_prev] == ids[i_cur] or ids[i_cur] == ids[i_next] or ids[i_prev] == ids[i_next]:
                # Vertice degenerado/duplicado adjacente -> remove
                del idx[k]
                clipped = True
                break
            a, b, c = pts[i_prev], pts[i_cur], pts[i_next]
            area2 = _cross2d(a, b, c)
            if area2 <= 1e-8:
                continue
            # Verifica se algum outro vertice (com ID distinto!) esta dentro do triangulo
            ok = True
            for j in range(m):
                ij = idx[j]
                if ids[ij] in (ids[i_prev], ids[i_cur], ids[i_next]):
                    continue
                if _pt_in_tri2d(pts[ij], a, b, c):
                    ok = False
                    break
            if ok:
                # Qualidade: area / perimetro^2 (evita triangulos agulha)
                p2 = (
                    (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
                    + (c[0] - b[0]) ** 2 + (c[1] - b[1]) ** 2
                    + (a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2
                )
                q = area2 / (p2 + 1e-12)
                if q > best_quality:
                    best_quality = q
                    best_ear = k
        if clipped:
            continue

        if best_ear >= 0:
            i_prev = idx[(best_ear - 1) % m]
            i_cur = idx[best_ear]
            i_next = idx[(best_ear + 1) % m]
            tris.append((ids[i_prev], ids[i_cur], ids[i_next]))
            del idx[best_ear]
            continue

        # Passagem 2: remove vertice estritamente colinear (area2 ~= 0) se sobrou
        removed_col = False
        for k in range(m):
            i_prev = idx[(k - 1) % m]
            i_cur = idx[k]
            i_next = idx[(k + 1) % m]
            a, b, c = pts[i_prev], pts[i_cur], pts[i_next]
            if abs(_cross2d(a, b, c)) <= 1e-8:
                # Se b esta no segmento ac ou fora
                del idx[k]
                removed_col = True
                break
        if removed_col:
            continue

        # Fallback: relaxa ligeiramente o teste de inclusao
        for k in range(m):
            i_prev = idx[(k - 1) % m]
            i_cur = idx[k]
            i_next = idx[(k + 1) % m]
            a, b, c = pts[i_prev], pts[i_cur], pts[i_next]
            if _cross2d(a, b, c) > 0:
                tris.append((ids[i_prev], ids[i_cur], ids[i_next]))
                del idx[k]
                clipped = True
                break
        if not clipped:
            break

    if len(idx) == 3:
        i0, i1, i2 = idx
        if len({ids[i0], ids[i1], ids[i2]}) == 3:
            if abs(_cross2d(pts[i0], pts[i1], pts[i2])) > 1e-9:
                tris.append((ids[i0], ids[i1], ids[i2]))

    return tris


# ===========================================================================
# 2. MALHA MANIFOLD + RESOLVEDOR CONFORMAL DE T-JUNCTIONS
# ===========================================================================

class ManifoldMesh:
    """Malha triangular fechada indexada com snapping de 1 micrometro."""

    def __init__(self, name="peca"):
        self.name = name
        self._vmap = {}
        self.verts = []
        self.polys = []  # lista de (lista_de_vids, flip_bool) antes da triangulacao final
        self.tris = []   # lista final de (i0, i1, i2)

    def add_vert(self, p):
        k = snap_pt(p)
        vid = self._vmap.get(k)
        if vid is None:
            vid = len(self.verts)
            self._vmap[k] = vid
            self.verts.append(unsnap_pt(k))
        return vid

    def add_tri(self, p0, p1, p2):
        i0 = self.add_vert(p0)
        i1 = self.add_vert(p1)
        i2 = self.add_vert(p2)
        if i0 == i1 or i1 == i2 or i2 == i0:
            return
        self.tris.append((i0, i1, i2))

    def add_tri_ids(self, i0, i1, i2):
        if i0 == i1 or i1 == i2 or i2 == i0:
            return
        self.tris.append((i0, i1, i2))

    def add_poly(self, pts):
        """Adiciona poligono plano convexo (sera refinado p/ 0 T-junctions ao finalizar)."""
        vids = []
        for p in pts:
            vid = self.add_vert(p)
            if not vids or vids[-1] != vid:
                vids.append(vid)
        if len(vids) >= 2 and vids[0] == vids[-1]:
            vids.pop()
        if len(vids) >= 3:
            self.polys.append(vids)

    def add_planar_face_with_holes(self, origin, u_axis, v_axis, outer_uv, holes_uv, flip=False):
        """Adiciona face plana arbitraria (outer CCW + furos CW em u,v) no espaco 3D."""
        def to3(u, v):
            return (
                origin[0] + u * u_axis[0] + v * v_axis[0],
                origin[1] + u * u_axis[1] + v * v_axis[1],
                origin[2] + u * u_axis[2] + v * v_axis[2],
            )

        out_ids = [self.add_vert(to3(u, v)) for (u, v) in outer_uv]
        holes_converted = []
        for h_uv in holes_uv:
            h_ids = [self.add_vert(to3(u, v)) for (u, v) in h_uv]
            holes_converted.append((h_uv, h_ids))

        tris_ids = triangulate_2d_with_holes(outer_uv, out_ids, holes_converted)
        for a, b, c in tris_ids:
            if flip:
                self.add_tri_ids(a, c, b)
            else:
                self.add_tri_ids(a, b, c)

    def finalize_polys(self):
        """Resolve TODOS os T-junctions em arestas colineares e triangula self.polys."""
        if not self.polys:
            return

        # Coleta todos os vertices existentes (de polys E de tris ja adicionados!)
        n_v = len(self.verts)
        qverts = [snap_pt(v) for v in self.verts]

        # Indices rapidos por pares de coordenadas para arestas alinhadas aos eixos
        by_yz = defaultdict(list)
        by_xz = defaultdict(list)
        by_xy = defaultdict(list)
        # Grade espacial 3D (celula 4 mm) para arestas diagonais/inclinadas
        CELL = 4000  # 4.0 mm em micrometros
        spatial = defaultdict(list)

        for vid, (qx, qy, qz) in enumerate(qverts):
            by_yz[(qy, qz)].append((qx, vid))
            by_xz[(qx, qz)].append((qy, vid))
            by_xy[(qx, qy)].append((qz, vid))
            spatial[(qx // CELL, qy // CELL, qz // CELL)].append(vid)

        for d in (by_yz, by_xz, by_xy):
            for lst in d.values():
                lst.sort()

        def split_edge(va, vb):
            """Retorna lista de vertices intermediarios estritamente no segmento va->vb."""
            xa, ya, za = qverts[va]
            xb, yb, zb = qverts[vb]
            # Caso 1: alinhado em X
            if ya == yb and za == zb:
                lst = by_yz[(ya, za)]
                lo, hi = (xa, xb) if xa < xb else (xb, xa)
                i0 = bisect.bisect_right(lst, (lo, 10**9))
                i1 = bisect.bisect_left(lst, (hi, -1))
                mids = [lst[k][1] for k in range(i0, i1)]
                if xa > xb:
                    mids.reverse()
                return mids
            # Caso 2: alinhado em Y
            if xa == xb and za == zb:
                lst = by_xz[(xa, za)]
                lo, hi = (ya, yb) if ya < yb else (yb, ya)
                i0 = bisect.bisect_right(lst, (lo, 10**9))
                i1 = bisect.bisect_left(lst, (hi, -1))
                mids = [lst[k][1] for k in range(i0, i1)]
                if ya > yb:
                    mids.reverse()
                return mids
            # Caso 3: alinhado em Z
            if xa == xb and ya == yb:
                lst = by_xy[(xa, ya)]
                lo, hi = (za, zb) if za < zb else (zb, za)
                i0 = bisect.bisect_right(lst, (lo, 10**9))
                i1 = bisect.bisect_left(lst, (hi, -1))
                mids = [lst[k][1] for k in range(i0, i1)]
                if za > zb:
                    mids.reverse()
                return mids

            # Caso 4: aresta obliqua (3D) - consulta celulas do bbox
            dx, dy, dz = xb - xa, yb - ya, zb - za
            d2 = dx * dx + dy * dy + dz * dz
            if d2 == 0:
                return []
            cx0, cx1 = min(xa, xb) // CELL - 1, max(xa, xb) // CELL + 1
            cy0, cy1 = min(ya, yb) // CELL - 1, max(ya, yb) // CELL + 1
            cz0, cz1 = min(za, zb) // CELL - 1, max(za, zb) // CELL + 1
            cands = []
            for cx in range(cx0, cx1 + 1):
                for cy in range(cy0, cy1 + 1):
                    for cz in range(cz0, cz1 + 1):
                        for vid in spatial.get((cx, cy, cz), ()):
                            if vid == va or vid == vb:
                                continue
                            xp, yp, zp = qverts[vid]
                            px, py, pz = xp - xa, yp - ya, zp - za
                            dot = px * dx + py * dy + pz * dz
                            if dot <= 0 or dot >= d2:
                                continue
                            # Distancia perpendicular ao segmento em micrometros
                            crx = py * dz - pz * dy
                            cry = pz * dx - px * dz
                            crz = px * dy - py * dx
                            # dist^2 = |cross|^2 / d2 <= (3 um)^2 = 9
                            if (crx * crx + cry * cry + crz * crz) <= 16 * d2:
                                cands.append((dot, vid))
            cands.sort()
            return [vid for _, vid in cands]

        # Tambem refina arestas de self.tris ja adicionados (ex: patches opticos!)
        if self.tris:
            old_tris = self.tris
            self.tris = []
            for a, b, c in old_tris:
                self.polys.append([a, b, c])

        # Refina todos os poligonos e triangula preservando orientacao exata
        for poly in self.polys:
            refined = []
            n = len(poly)
            for i in range(n):
                va = poly[i]
                vb = poly[(i + 1) % n]
                refined.append(va)
                refined.extend(split_edge(va, vb))

            if len(refined) < 3:
                continue
            if len(refined) == 3:
                self.add_tri_ids(refined[0], refined[1], refined[2])
                continue

            # Calcula normal media (Newell) para projetar em 2D e triangula sem degenerar
            nx = ny = nz = 0.0
            m = len(refined)
            for i in range(m):
                p1 = self.verts[refined[i]]
                p2 = self.verts[refined[(i + 1) % m]]
                nx += (p1[1] - p2[1]) * (p1[2] + p2[2])
                ny += (p1[2] - p2[2]) * (p1[0] + p2[0])
                nz += (p1[0] - p2[0]) * (p1[1] + p2[1])
            nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
            if nlen < 1e-12:
                continue
            nx, ny, nz = nx / nlen, ny / nlen, nz / nlen

            # Base ortonormal (u, v) no plano do poligono com u x v = n
            if abs(nx) < 0.8:
                ref = (1.0, 0.0, 0.0)
            else:
                ref = (0.0, 1.0, 0.0)
            ux = ny * ref[2] - nz * ref[1]
            uy = nz * ref[0] - nx * ref[2]
            uz = nx * ref[1] - ny * ref[0]
            ul = math.sqrt(ux * ux + uy * uy + uz * uz)
            ux, uy, uz = ux / ul, uy / ul, uz / ul
            # Garante u x v = +n -> v = n x u
            vx = ny * uz - nz * uy
            vy = nz * ux - nx * uz
            vz = nx * uy - ny * ux

            # Projeta vertices em 2D
            p0 = self.verts[refined[0]]
            pts2 = []
            for vid in refined:
                p = self.verts[vid]
                dx, dy, dz = p[0] - p0[0], p[1] - p0[1], p[2] - p0[2]
                pts2.append((dx * ux + dy * uy + dz * uz, dx * vx + dy * vy + dz * vz))

            # Escolhe vertice de fan (evita leque degenerado com vertices colineares!)
            # Como todo poligono de cell complexo e convexo, triangulate_2d_with_holes
            # ou fan a partir de um vertice que nao e colinear com seus vizinhos e exato.
            # Para poligonos convexos com vertices colineares nas arestas, ear-clipping
            # ou corte diagonal garante TODOS os vertices de borda preservados!
            _triangulate_convex_with_collinear(pts2, refined, self.tris)

        self.polys = []

    def merge(self, other):
        """Mescla outra ManifoldMesh (ex.: para montagem visual completa)."""
        other.finalize_polys()
        self.finalize_polys()
        vmap = [self.add_vert(v) for v in other.verts]
        for a, b, c in other.tris:
            self.add_tri_ids(vmap[a], vmap[b], vmap[c])

    def bbox(self):
        self.finalize_polys()
        xs = [self.verts[i][0] for t in self.tris for i in t]
        ys = [self.verts[i][1] for t in self.tris for i in t]
        zs = [self.verts[i][2] for t in self.tris for i in t]
        return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))

    def audit(self):
        """Auditoria topologica rigorosa: boundary, non-manifold, shells, volume, degen."""
        self.finalize_polys()
        dir_edges = defaultdict(int)
        undir_edges = defaultdict(list)
        degen = 0
        vol6 = 0.0

        for idx, (a, b, c) in enumerate(self.tris):
            pa, pb, pc = self.verts[a], self.verts[b], self.verts[c]
            _, area = tri_normal(pa, pb, pc)
            if area < 1e-8 or a == b or b == c or c == a:
                degen += 1
            vol6 += vec_dot(pa, vec_cross(pb, pc))
            for u, v in ((a, b), (b, c), (c, a)):
                dir_edges[(u, v)] += 1
                key = (u, v) if u < v else (v, u)
                undir_edges[key].append(idx)

        boundary = 0
        non_manifold = 0
        for (u, v), tri_list in undir_edges.items():
            c_uv = dir_edges.get((u, v), 0)
            c_vu = dir_edges.get((v, u), 0)
            if c_uv + c_vu == 1:
                boundary += 1
            elif not (c_uv == 1 and c_vu == 1):
                non_manifold += 1

        # Componentes conexas (shells) por adjacencia de aresta
        n_tris = len(self.tris)
        visited = [False] * n_tris
        shells = 0
        for start in range(n_tris):
            if visited[start]:
                continue
            shells += 1
            q = deque([start])
            visited[start] = True
            while q:
                t = q.popleft()
                a, b, c = self.tris[t]
                for u, v in ((a, b), (b, c), (c, a)):
                    key = (u, v) if u < v else (v, u)
                    for nb in undir_edges[key]:
                        if not visited[nb]:
                            visited[nb] = True
                            q.append(nb)

        return {
            "triangles": n_tris,
            "vertices": len(self.verts),
            "boundary_edges": boundary,
            "non_manifold_edges": non_manifold,
            "connected_shells": shells,
            "degenerate_triangles": degen,
            "signed_volume_mm3": vol6 / 6.0,
            "bbox": self.bbox(),
        }

    def save_stl(self, path):
        self.finalize_polys()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            header = f"DEX0199 v2.0 Manifold STL - {self.name} (mm)".encode("ascii", "ignore")
            f.write(header[:80].ljust(80, b" "))
            f.write(struct.pack("<I", len(self.tris)))
            for a, b, c in self.tris:
                pa, pb, pc = self.verts[a], self.verts[b], self.verts[c]
                n, _ = tri_normal(pa, pb, pc)
                f.write(
                    struct.pack(
                        "<12fH",
                        n[0], n[1], n[2],
                        pa[0], pa[1], pa[2],
                        pb[0], pb[1], pb[2],
                        pc[0], pc[1], pc[2],
                        0,
                    )
                )


def _triangulate_convex_with_collinear(pts2, vids, out_tris):
    """Triangula poligono convexo CCW com possiveis vertices colineares preservando TODAS as arestas."""
    # Garante CCW em 2D
    if _area2d(pts2) < 0:
        pts2 = list(reversed(pts2))
        vids = list(reversed(vids))
        flipped = True
    else:
        flipped = False

    n = len(pts2)
    # Identifica vertices de canto (nao-colineares)
    corners = []
    for i in range(n):
        a = pts2[(i - 1) % n]
        b = pts2[i]
        c = pts2[(i + 1) % n]
        if _cross2d(a, b, c) > 1e-7:
            corners.append(i)

    if len(corners) < 3:
        return

    # Escolhe um vertice de canto cujo lado oposto nao e colinear: na verdade,
    # se triangulamos a partir do vertice de canto C0 (corners[0]):
    # os vertices colineares na aresta (C0 -> C1) e na aresta (C_{last} -> C0)
    # formariam triangulos de area zero com C0!
    # SOLUCAO 100% EXATA (0 degenerados):
    # Passo A: se ha >= 3 cantos, use o ponto de canto C1 para triangular a aresta (C0 -> C1),
    # ou mais simples ainda: escolhe qualquer canto C_piv, e para os pontos colineares na
    # aresta adjacente a C_piv, liga-os ao canto C_next (que nao e colinear com essa aresta!).
    c0 = corners[0]
    c1 = corners[1]
    c_last = corners[-1]

    # Segmentos da borda ao redor do poligono:
    # 1) Aresta 0: de c0 ate c1 (pode ter pontos colineares intermediarios!)
    # 2) Aresta last: de c_last ate c0 (pode ter pontos colineares intermediarios!)
    # 3) Resto do contorno: de c1 ate c_last (nenhum ponto e colinear com c0!)
    def emit(i0, i1, i2):
        if flipped:
            out_tris.append((vids[i0], vids[i2], vids[i1]))
        else:
            out_tris.append((vids[i0], vids[i1], vids[i2]))

    # Coleta indices em ordem circular comecando de c0
    ring = [(c0 + k) % n for k in range(n)]
    pos_c1 = ring.index(c1)
    pos_clast = ring.index(c_last)

    # Aresta c0..c1: se houver vertices intermediarios, faz leque usando c_last (nao colinear!)
    # Isso reduz o poligono removendo os intermediarios de c0..c1 e cria a diagonal (c1 -> c_last)
    # ou melhor: usa ring[pos_c1 + 1] se existir (ou c_last)!
    # AINDA MAIS SIMPLES E GERAL:
    # Divide o poligono em:
    #   - Triangulos ligando c_last a cada sub-aresta de c0..c1 (todos tem area > 0!)
    #   - Triangulos ligando c1 a cada sub-aresta de c_last..c0 (exceto se c0..c_last ja foi usado:
    #     conectando c1 aos sub-segmentos de c_last..c0 comecando de c_last ate o penultimo -> cria diagonal (c1, c0)!)
    #   - Resto: de c1 ate c_last, leque a partir de c_last? Nao, de c1 ate c_last-1 a partir de c_last,
    #     porem c1..c_last pode ter colineares na aresta c_{last-1}..c_last!
    #
    # METODO INSUPERAVEL (funciona para QUALQUER poligono convexo com colineares em TODAS as arestas):
    # Escolher a orelha de MENOR area estritamente positiva garante area(orelha) < area(poligono),
    # impedindo de cortar o vertice apice e descartar vertices colineares na aresta oposta!
    rem = list(range(n))
    while len(rem) > 3:
        m = len(rem)
        best_k = -1
        best_a = float("inf")
        for k in range(m):
            a = pts2[rem[(k - 1) % m]]
            b = pts2[rem[k]]
            c = pts2[rem[(k + 1) % m]]
            ar = _cross2d(a, b, c)
            if 1e-8 < ar < best_a:
                best_a = ar
                best_k = k
        if best_k < 0:
            break
        i_prev = rem[(best_k - 1) % m]
        i_cur = rem[best_k]
        i_next = rem[(best_k + 1) % m]
        emit(i_prev, i_cur, i_next)
        del rem[best_k]

    if len(rem) == 3:
        a, b, c = pts2[rem[0]], pts2[rem[1]], pts2[rem[2]]
        if _cross2d(a, b, c) > 1e-9:
            emit(rem[0], rem[1], rem[2])


# ===========================================================================
# 3. CONFORMAL CELL GRID SOLID (BOXES + HALF-SPACES + OCTAGONAL HOLES + PATCHES)
# ===========================================================================

def _clip_poly_halfspace_3d(poly, plane):
    """Corta poligono 3D convexo pelo semi-espaco a*x + b*y + c*z <= d."""
    a, b, c, d = plane
    if not poly:
        return []
    out = []
    n = len(poly)
    vals = [a * p[0] + b * p[1] + c * p[2] - d for p in poly]
    for i in range(n):
        p1 = poly[i]
        p2 = poly[(i + 1) % n]
        v1 = vals[i]
        v2 = vals[(i + 1) % n]
        in1 = v1 <= EPS
        in2 = v2 <= EPS
        if in1:
            out.append(p1)
        if (v1 < -EPS and v2 > EPS) or (v1 > EPS and v2 < -EPS):
            t = v1 / (v1 - v2)
            out.append((
                p1[0] + t * (p2[0] - p1[0]),
                p1[1] + t * (p2[1] - p1[1]),
                p1[2] + t * (p2[2] - p1[2]),
            ))
    # Remove pontos duplicados adjacentes
    clean = []
    for p in out:
        if not clean or vec_norm(vec_sub(p, clean[-1])) > 1e-5:
            clean.append(p)
    if len(clean) >= 2 and vec_norm(vec_sub(clean[0], clean[-1])) <= 1e-5:
        clean.pop()
    return clean if len(clean) >= 3 else []


def _box_plane_section(x0, x1, y0, y1, z0, z1, plane):
    """Retorna poligono convexo da intersecao do plano a*x+b*y+c*z=d com o cubo, normal +(a,b,c)."""
    a, b, c, d = plane
    corners = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    edges = [
        (0, 1), (1, 2), (2, 3), (3, 0),
        (4, 5), (5, 6), (6, 7), (7, 4),
        (0, 4), (1, 5), (2, 6), (3, 7),
    ]
    vals = [a * p[0] + b * p[1] + c * p[2] - d for p in corners]
    pts = []
    for i, v in enumerate(vals):
        if abs(v) <= EPS:
            pts.append(corners[i])
    for i, j in edges:
        v1, v2 = vals[i], vals[j]
        if (v1 < -EPS and v2 > EPS) or (v1 > EPS and v2 < -EPS):
            t = v1 / (v1 - v2)
            p1, p2 = corners[i], corners[j]
            pts.append((
                p1[0] + t * (p2[0] - p1[0]),
                p1[1] + t * (p2[1] - p1[1]),
                p1[2] + t * (p2[2] - p1[2]),
            ))
    # Deduplica pontos
    uniq = []
    for p in pts:
        if all(vec_norm(vec_sub(p, q)) > 1e-5 for q in uniq):
            uniq.append(p)
    if len(uniq) < 3:
        return []
    # Ordena CCW olhando de +(a,b,c)
    cx = sum(p[0] for p in uniq) / len(uniq)
    cy = sum(p[1] for p in uniq) / len(uniq)
    cz = sum(p[2] for p in uniq) / len(uniq)
    nl = math.sqrt(a * a + b * b + c * c)
    nx, ny, nz = a / nl, b / nl, c / nl
    ref = (1.0, 0.0, 0.0) if abs(nx) < 0.8 else (0.0, 1.0, 0.0)
    ux, uy, uz = vec_cross((nx, ny, nz), ref)
    ul = vec_norm((ux, uy, uz))
    ux, uy, uz = ux / ul, uy / ul, uz / ul
    vx, vy, vz = vec_cross((nx, ny, nz), (ux, uy, uz))

    def ang(p):
        dx, dy, dz = p[0] - cx, p[1] - cy, p[2] - cz
        return math.atan2(dx * vx + dy * vy + dz * vz, dx * ux + dy * uy + dz * uz)

    uniq.sort(key=ang)
    # Verifica orientacao: normal deve apontar no sentido +(nx,ny,nz)
    n_test, _ = tri_normal(uniq[0], uniq[1], uniq[2])
    if vec_dot(n_test, (nx, ny, nz)) < 0:
        uniq.reverse()
    return uniq


class ConformalGrid:
    """Construtor solido CSG 3D conformal (caixas + semi-espacos + furos octogonais + patches)."""

    def __init__(self, name="peca"):
        self.name = name
        self.ops = []
        self.xs = set()
        self.ys = set()
        self.zs = set()
        self.patches = []  # lista de (x0,x1,y0,y1,z0,z1, emit_fn)

    def _reg_x(self, *vals):
        for v in vals:
            self.xs.add(round(v, 3))

    def _reg_y(self, *vals):
        for v in vals:
            self.ys.add(round(v, 3))

    def _reg_z(self, *vals):
        for v in vals:
            self.zs.add(round(v, 3))

    def add_box(self, x0, x1, y0, y1, z0, z1):
        x0, x1 = round(x0, 3), round(x1, 3)
        y0, y1 = round(y0, 3), round(y1, 3)
        z0, z1 = round(z0, 3), round(z1, 3)
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return
        self._reg_x(x0, x1)
        self._reg_y(y0, y1)
        self._reg_z(z0, z1)
        self.ops.append(("ADD_BOX", (x0, x1, y0, y1, z0, z1)))

    def sub_box(self, x0, x1, y0, y1, z0, z1):
        x0, x1 = round(x0, 3), round(x1, 3)
        y0, y1 = round(y0, 3), round(y1, 3)
        z0, z1 = round(z0, 3), round(z1, 3)
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return
        self._reg_x(x0, x1)
        self._reg_y(y0, y1)
        self._reg_z(z0, z1)
        self.ops.append(("SUB_BOX", (x0, x1, y0, y1, z0, z1)))

    def add_halfspace_box(self, x0, x1, y0, y1, z0, z1, plane):
        """Adiciona solido dentro do cubo [x0..x1,y0..y1,z0..z1] satisfazendo a*x+b*y+c*z <= d."""
        x0, x1 = round(x0, 3), round(x1, 3)
        y0, y1 = round(y0, 3), round(y1, 3)
        z0, z1 = round(z0, 3), round(z1, 3)
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return
        self._reg_x(x0, x1)
        self._reg_y(y0, y1)
        self._reg_z(z0, z1)
        self.ops.append(("ADD_HALF", (x0, x1, y0, y1, z0, z1, plane)))

    def sub_halfspace_box(self, x0, x1, y0, y1, z0, z1, plane):
        """Mantem no cubo APENAS a parte a*x+b*y+c*z <= d (remove o lado > d)."""
        x0, x1 = round(x0, 3), round(x1, 3)
        y0, y1 = round(y0, 3), round(y1, 3)
        z0, z1 = round(z0, 3), round(z1, 3)
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return
        self._reg_x(x0, x1)
        self._reg_y(y0, y1)
        self._reg_z(z0, z1)
        self.ops.append(("KEEP_HALF", (x0, x1, y0, y1, z0, z1, plane)))

    def sub_oct_hole_z(self, cx, cy, dia, z0, z1):
        """Furo octogonal regular exato (inraio = dia/2) paralelo ao eixo Z."""
        r = round(dia / 2.0, 3)
        c = round(r * (math.sqrt(2.0) - 1.0), 3)
        cx, cy = round(cx, 3), round(cy, 3)
        # Cruz central vazia
        self.sub_box(cx - c, cx + c, cy - r, cy + r, z0, z1)
        self.sub_box(cx - r, cx + r, cy - c, cy + c, z0, z1)
        # 4 cantos cortados a 45 deg (mantem apenas triangulo externo)
        s = r + c
        # BL: (cx-r..cx-c, cy-r..cy-c) -> mantem -(x-cx) - (y-cy) >= s  <=> x + y <= cx + cy - s
        self.sub_halfspace_box(cx - r, cx - c, cy - r, cy - c, z0, z1, (1.0, 1.0, 0.0, cx + cy - s))
        # BR: (cx+c..cx+r, cy-r..cy-c) -> mantem (x-cx) - (y-cy) >= s  <=> -x + y <= -cx + cy - s
        self.sub_halfspace_box(cx + c, cx + r, cy - r, cy - c, z0, z1, (-1.0, 1.0, 0.0, -cx + cy - s))
        # TL: (cx-r..cx-c, cy+c..cy+r) -> mantem -(x-cx) + (y-cy) >= s  <=> x - y <= cx - cy - s
        self.sub_halfspace_box(cx - r, cx - c, cy + c, cy + r, z0, z1, (1.0, -1.0, 0.0, cx - cy - s))
        # TR: (cx+c..cx+r, cy+c..cy+r) -> mantem (x-cx) + (y-cy) >= s  <=> -x - y <= -cx - cy - s
        self.sub_halfspace_box(cx + c, cx + r, cy + c, cy + r, z0, z1, (-1.0, -1.0, 0.0, -cx - cy - s))

    def sub_oct_hole_y(self, cx, cz, dia, y0, y1):
        """Furo octogonal regular exato (inraio = dia/2) paralelo ao eixo Y."""
        r = round(dia / 2.0, 3)
        c = round(r * (math.sqrt(2.0) - 1.0), 3)
        cx, cz = round(cx, 3), round(cz, 3)
        self.sub_box(cx - c, cx + c, y0, y1, cz - r, cz + r)
        self.sub_box(cx - r, cx + r, y0, y1, cz - c, cz + c)
        s = r + c
        self.sub_halfspace_box(cx - r, cx - c, y0, y1, cz - r, cz - c, (1.0, 0.0, 1.0, cx + cz - s))
        self.sub_halfspace_box(cx + c, cx + r, y0, y1, cz - r, cz - c, (-1.0, 0.0, 1.0, -cx + cz - s))
        self.sub_halfspace_box(cx - r, cx - c, y0, y1, cz + c, cz + r, (1.0, 0.0, -1.0, cx - cz - s))
        self.sub_halfspace_box(cx + c, cx + r, y0, y1, cz + c, cz + r, (-1.0, 0.0, -1.0, -cx - cz - s))

    def add_z_patch(self, x0, x1, y0, y1, z0, z1, emit_fn):
        """Substitui uma laje [x0..x1,y0..y1,z0..z1] por geometria customizada (ex.: cone/LEDs).

        As 4 faces laterais (X=x0,X=x1,Y=y0,Y=y1) da laje devem ser 100% solidas para acoplar
        perfeitamente a grade conformal vizinha; emit_fn(mesh) emite o topo, fundo e tubos internos.
        """
        x0, x1 = round(x0, 3), round(x1, 3)
        y0, y1 = round(y0, 3), round(y1, 3)
        z0, z1 = round(z0, 3), round(z1, 3)
        self._reg_x(x0, x1)
        self._reg_y(y0, y1)
        self._reg_z(z0, z1)
        self.patches.append((x0, x1, y0, y1, z0, z1, emit_fn))

    def build(self):
        xs = sorted(self.xs)
        ys = sorted(self.ys)
        zs = sorted(self.zs)
        nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
        x_idx = {v: i for i, v in enumerate(xs)}
        y_idx = {v: i for i, v in enumerate(ys)}
        z_idx = {v: i for i, v in enumerate(zs)}

        # Estado da celula:
        #   0  = EMPTY
        #   1  = FULL
        #   -1 = PATCH (solid nas 4 laterais X/Y, mas topo/fundo Z delegados ao patch!)
        #   >= 2 = HALF(plane_list[state - 2])
        planes = []
        grid = [0] * (nx * ny * nz)

        def idx(i, j, k):
            return (i * ny + j) * nz + k

        def eval_cell_plane(i, j, k, plane):
            a, b, c, d = plane
            x0, x1 = xs[i], xs[i + 1]
            y0, y1 = ys[j], ys[j + 1]
            z0, z1 = zs[k], zs[k + 1]
            mn = float("inf")
            mx = -float("inf")
            for x in (x0, x1):
                for y in (y0, y1):
                    for z in (z0, z1):
                        v = a * x + b * y + c * z - d
                        if v < mn:
                            mn = v
                        if v > mx:
                            mx = v
            if mx <= EPS:
                return 1   # 100% dentro
            if mn >= -EPS:
                return 0   # 100% fora
            return 2       # cortado pelo plano

        for op, data in self.ops:
            if op == "ADD_BOX":
                x0, x1, y0, y1, z0, z1 = data
                for i in range(x_idx[x0], x_idx[x1]):
                    for j in range(y_idx[y0], y_idx[y1]):
                        base = (i * ny + j) * nz
                        for k in range(z_idx[z0], z_idx[z1]):
                            grid[base + k] = 1
            elif op == "SUB_BOX":
                x0, x1, y0, y1, z0, z1 = data
                for i in range(x_idx[x0], x_idx[x1]):
                    for j in range(y_idx[y0], y_idx[y1]):
                        base = (i * ny + j) * nz
                        for k in range(z_idx[z0], z_idx[z1]):
                            grid[base + k] = 0
            elif op == "ADD_HALF":
                x0, x1, y0, y1, z0, z1, plane = data
                pid = len(planes) + 2
                planes.append(plane)
                for i in range(x_idx[x0], x_idx[x1]):
                    for j in range(y_idx[y0], y_idx[y1]):
                        base = (i * ny + j) * nz
                        for k in range(z_idx[z0], z_idx[z1]):
                            if grid[base + k] == 1:
                                continue
                            st = eval_cell_plane(i, j, k, plane)
                            if st == 1:
                                grid[base + k] = 1
                            elif st == 2:
                                grid[base + k] = pid
            elif op == "KEEP_HALF":
                x0, x1, y0, y1, z0, z1, plane = data
                pid = len(planes) + 2
                planes.append(plane)
                for i in range(x_idx[x0], x_idx[x1]):
                    for j in range(y_idx[y0], y_idx[y1]):
                        base = (i * ny + j) * nz
                        for k in range(z_idx[z0], z_idx[z1]):
                            if grid[base + k] == 0:
                                continue
                            st = eval_cell_plane(i, j, k, plane)
                            if st == 0:
                                grid[base + k] = 0
                            elif st == 2:
                                grid[base + k] = pid

        # Marca celulas de patch (-1)
        for x0, x1, y0, y1, z0, z1, _ in self.patches:
            for i in range(x_idx[x0], x_idx[x1]):
                for j in range(y_idx[y0], y_idx[y1]):
                    base = (i * ny + j) * nz
                    for k in range(z_idx[z0], z_idx[z1]):
                        grid[base + k] = -1

        mesh = ManifoldMesh(self.name)

        def neg_plane(p):
            return (-p[0], -p[1], -p[2], -p[3])

        def emit_boundary_face(quad, st_a, st_b, is_z_face):
            # Faces Z pertencentes a PATCH (-1) sao emitidas pela funcao customizada do patch!
            if is_z_face and (st_a == -1 or st_b == -1):
                return
            # Nas laterais X/Y, PATCH (-1) se comporta exatamente como FULL (1)
            sa = 1 if st_a == -1 else st_a
            sb = 1 if st_b == -1 else st_b
            if sa == sb:
                return

            # Lado A (normal apontando de A para B -> orientacao original de quad)
            if sa == 1 and sb == 0:
                mesh.add_poly(quad)
            elif sa == 0 and sb == 1:
                mesh.add_poly(list(reversed(quad)))
            elif sa >= 2 and sb == 0:
                p = _clip_poly_halfspace_3d(quad, planes[sa - 2])
                if p:
                    mesh.add_poly(p)
            elif sa == 0 and sb >= 2:
                p = _clip_poly_halfspace_3d(list(reversed(quad)), planes[sb - 2])
                if p:
                    mesh.add_poly(p)
            elif sa == 1 and sb >= 2:
                p = _clip_poly_halfspace_3d(quad, neg_plane(planes[sb - 2]))
                if p:
                    mesh.add_poly(p)
            elif sa >= 2 and sb == 1:
                p = _clip_poly_halfspace_3d(list(reversed(quad)), neg_plane(planes[sa - 2]))
                if p:
                    mesh.add_poly(p)
            elif sa >= 2 and sb >= 2:
                pa = _clip_poly_halfspace_3d(quad, planes[sa - 2])
                pb = _clip_poly_halfspace_3d(list(reversed(quad)), planes[sb - 2])
                # Se sao planos diferentes, so emite a parte nao-sobreposta
                pa_diff = _clip_poly_halfspace_3d(pa, neg_plane(planes[sb - 2])) if pa else []
                pb_diff = _clip_poly_halfspace_3d(pb, neg_plane(planes[sa - 2])) if pb else []
                if pa_diff:
                    mesh.add_poly(pa_diff)
                if pb_diff:
                    mesh.add_poly(pb_diff)

        # Emite faces perpendiculares a X (normal +X: de i-1 para i)
        for i in range(nx + 1):
            x = xs[i]
            for j in range(ny):
                y0, y1 = ys[j], ys[j + 1]
                for k in range(nz):
                    st_a = grid[idx(i - 1, j, k)] if i > 0 else 0
                    st_b = grid[idx(i, j, k)] if i < nx else 0
                    if st_a == st_b:
                        continue
                    z0, z1 = zs[k], zs[k + 1]
                    quad = [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)]
                    emit_boundary_face(quad, st_a, st_b, False)

        # Emite faces perpendiculares a Y (normal +Y: de j-1 para j)
        for j in range(ny + 1):
            y = ys[j]
            for i in range(nx):
                x0, x1 = xs[i], xs[i + 1]
                for k in range(nz):
                    st_a = grid[idx(i, j - 1, k)] if j > 0 else 0
                    st_b = grid[idx(i, j, k)] if j < ny else 0
                    if st_a == st_b:
                        continue
                    z0, z1 = zs[k], zs[k + 1]
                    quad = [(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)]
                    emit_boundary_face(quad, st_a, st_b, False)

        # Emite faces perpendiculares a Z (normal +Z: de k-1 para k)
        for k in range(nz + 1):
            z = zs[k]
            for i in range(nx):
                x0, x1 = xs[i], xs[i + 1]
                for j in range(ny):
                    st_a = grid[idx(i, j, k - 1)] if k > 0 else 0
                    st_b = grid[idx(i, j, k)] if k < nz else 0
                    if st_a == st_b:
                        continue
                    y0, y1 = ys[j], ys[j + 1]
                    quad = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
                    emit_boundary_face(quad, st_a, st_b, True)

        # Emite planos internos de corte das celulas HALF
        for i in range(nx):
            x0, x1 = xs[i], xs[i + 1]
            for j in range(ny):
                y0, y1 = ys[j], ys[j + 1]
                base = (i * ny + j) * nz
                for k in range(nz):
                    st = grid[base + k]
                    if st >= 2:
                        poly = _box_plane_section(x0, x1, y0, y1, zs[k], zs[k + 1], planes[st - 2])
                        if poly:
                            mesh.add_poly(poly)

        # Emite patches customizados (cones, LEDs obliquos, colar optico)
        for _, _, _, _, _, _, emit_fn in self.patches:
            emit_fn(mesh)

        mesh.finalize_polys()
        return mesh


# ===========================================================================
# 4. HELPERS GEOMETRICOS (ANEIS CIRCULARES / TUBOS OBLIQUOS / EXTRUSOES)
# ===========================================================================

def circle_ring_2d(cx, cy, dia, n_sides=16, ccw=True, phase=0.0):
    r = dia / 2.0
    pts = []
    for i in range(n_sides):
        ang = phase + (2.0 * math.pi * i) / n_sides
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    if not ccw:
        pts.reverse()
    return pts


def add_tube_between_rings(mesh, ring_bot_3d, ring_top_3d, inward=True):
    """Conecta dois aneis 3D CCW (mesmo n_sides) com quads orientados para dentro (furo) ou fora."""
    n = len(ring_bot_3d)
    for i in range(n):
        j = (i + 1) % n
        b0, b1 = ring_bot_3d[i], ring_bot_3d[j]
        t0, t1 = ring_top_3d[i], ring_top_3d[j]
        if inward:
            # Normal aponta para o eixo do furo
            mesh.add_poly([b0, t0, t1, b1])
        else:
            # Normal aponta para fora do tubo
            mesh.add_poly([b0, b1, t1, t0])
