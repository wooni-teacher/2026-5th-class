# 🌳 독서 나무 학교 (Blender bpy · bmesh + mathutils.noise) → reading/school.bin
# 좌표: 게임의 학교 그룹 안 좌표 그대로 (x 오른쪽, y 위, 앞면 = -z) · 학교 본관 x ±11.5 · 앞벽 z -2.5 · 탑 x ±2.5 앞 z -4
# 묶음(gid): 1 담쟁이 · 2 뿌리·아래 줄기 · 3 위 줄기·가지·아치 · 4 잎 1 · 5 책장 구멍·꽃밭 · 6 잎 2·늘어진 덩굴 · 7 책 등불 · 8 현판·이정표
import bpy, bmesh, math, struct, json, sys, random
from mathutils import Vector, noise
OUT = sys.argv[-1]
random.seed(7)
G = {}
def add_tri(g, a, b, c, na, nb, nc, ca, cb, cc):
    G.setdefault(g, []).extend([(a, na, ca), (b, nb, cb), (c, nc, cc)])
def lerp(a, b, t): return a + (b - a) * t
def clamp(x): return max(0.0, min(1.0, x))
def mix(c1, c2, t): return tuple(lerp(c1[i], c2[i], t) for i in range(3))

# ---------- 줄기 · 가지 (관) ----------
def catmull(P, n=6):
    out = []
    for i in range(len(P) - 1):
        p0 = P[max(0, i - 1)]; p1 = P[i]; p2 = P[i + 1]; p3 = P[min(len(P) - 1, i + 2)]
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1]); return out
BARK = (0.56, 0.37, 0.21); BARK2 = (0.40, 0.25, 0.13); BARK3 = (0.70, 0.50, 0.31)
def tube(g, pts, r0, r1, seg=9, flare=0.0, rough=0.10, seed=0.0, cap=True, col=None):
    P = catmull([Vector(p) for p in pts], 5); n = len(P); rings = []
    up = Vector((0, 0, 1))
    for i, p in enumerate(P):
        t = i / (n - 1); d = (P[min(n - 1, i + 1)] - P[max(0, i - 1)]).normalized()
        ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
        a = d.cross(ref).normalized(); b = d.cross(a).normalized()
        r = lerp(r0, r1, t) * (1 + flare * (1 - t) ** 6); ring = []
        for k in range(seg):
            th = 2 * math.pi * k / seg; dirv = a * math.cos(th) + b * math.sin(th)
            q = p + dirv * r; nz = noise.noise(q * 1.7 + Vector((seed, 0, 0)))
            rr = r * (1 + rough * nz + 0.07 * math.sin(th * 5 + p.y * 1.3 + seed))
            v = p + dirv * rr
            tone = clamp(0.5 + 0.9 * nz + 0.25 * math.sin(th * 5 + p.y * 1.3 + seed))
            c = col or mix(mix(BARK2, BARK, tone), BARK3, 0.2 * tone)
            ring.append((v, dirv, c))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(seg):
            k2 = (k + 1) % seg; A = rings[i][k]; B = rings[i][k2]; C = rings[i + 1][k2]; D = rings[i + 1][k]
            add_tri(g, A[0], C[0], B[0], A[1], C[1], B[1], A[2], C[2], B[2]); add_tri(g, A[0], D[0], C[0], A[1], D[1], C[1], A[2], D[2], C[2])
    if cap:
        e = rings[-1]; cen = P[-1]; dn = (P[-1] - P[-2]).normalized()
        for k in range(seg): k2 = (k + 1) % seg; add_tri(g, e[k][0], e[k2][0], cen, dn, dn, dn, e[k][2], e[k2][2], BARK3)

# ---------- 잎 덩이 (noise로 울퉁불퉁) ----------
LEAF_D = (0.26, 0.48, 0.15); LEAF_M = (0.44, 0.69, 0.22); LEAF_L = (0.70, 0.86, 0.33); LEAF_Y = (0.80, 0.88, 0.42)
def lump(g, c, r, sy=0.72, seed=0.0, sub=2):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    for v in bm.verts:
        d = v.co.normalized(); n1 = noise.noise(d * 2.2 + Vector((seed, seed * 0.3, 0))); n2 = noise.noise(d * 6.0 + Vector((0, seed, 0)))
        k = 1 + 0.26 * n1 + 0.10 * n2; v.co = Vector((d.x * r * k, d.y * r * k * 1.0, d.z * r * k * sy))
    bm.normal_update()
    for f in bm.faces:
        vs = []
        for v in f.verts:
            p = Vector((v.co.x + c[0], v.co.z + c[1], -v.co.y + c[2]))  # z위(bmesh) → y위(게임)
            nn = Vector((v.normal.x, v.normal.z, -v.normal.y))
            h = clamp(0.5 + v.co.z / (r * sy * 2.2)); sp = noise.noise(p * 3.1)
            col = mix(mix(LEAF_D, LEAF_M, h), LEAF_L, clamp(h - 0.45 + 0.6 * sp)); col = mix(col, LEAF_Y, clamp(sp - 0.55) * 1.5)
            vs.append((p, nn, col))
        for i in range(1, len(vs) - 1): add_tri(g, vs[0][0], vs[i][0], vs[i + 1][0], vs[0][1], vs[i][1], vs[i + 1][1], vs[0][2], vs[i][2], vs[i + 1][2])
    bm.free()

# ---------- 잎 한 장 (덩굴) ----------
def leaf(g, p, nrm, s, rot, col):
    nrm = Vector(nrm).normalized(); ref = Vector((0, 1, 0)) if abs(nrm.y) < 0.9 else Vector((1, 0, 0))
    a = nrm.cross(ref).normalized(); b = nrm.cross(a).normalized()
    ca, sa = math.cos(rot), math.sin(rot); u = a * ca + b * sa; w = -a * sa + b * ca
    p = Vector(p); P0 = p - u * s; P1 = p + w * s * 0.6; P2 = p + u * s; P3 = p - w * s * 0.6
    dk = mix(col, (0.1, 0.25, 0.08), 0.3)
    add_tri(g, P0, P1, P2, nrm, nrm, nrm, dk, col, col); add_tri(g, P0, P2, P3, nrm, nrm, nrm, dk, col, col)

def vine(g, pts, n_leaf, spread, nrm, seed, size=0.2):
    P = catmull([Vector(p) for p in pts], 8)
    tube(g, pts, 0.045, 0.03, seg=4, rough=0.0, cap=False, col=(0.30, 0.33, 0.12))
    for i in range(n_leaf):
        t = random.random(); idx = t * (len(P) - 1); j = int(idx); q = P[j].lerp(P[min(len(P) - 1, j + 1)], idx - j)
        off = Vector((random.uniform(-spread, spread), random.uniform(-spread, spread) * 0.6, 0)); q = q + off + Vector(nrm) * random.uniform(0.02, 0.1)
        col = random.choice([LEAF_D, LEAF_M, LEAF_M, LEAF_L, (0.28, 0.52, 0.18)])
        leaf(g, q, Vector(nrm) + Vector((random.uniform(-.4, .4), random.uniform(-.2, .5), 0)), size * random.uniform(0.75, 1.3), random.uniform(0, 6.28), col)

# ---------- 상자 ----------
def box(g, c, s, col, emis=None):
    x, y, z = c; sx, sy, sz = s[0] / 2, s[1] / 2, s[2] / 2
    F = [((1, 0, 0), [(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)]), ((-1, 0, 0), [(-1, -1, 1), (-1, 1, 1), (-1, 1, -1), (-1, -1, -1)]),
         ((0, 1, 0), [(-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)]), ((0, -1, 0), [(-1, -1, 1), (-1, -1, -1), (1, -1, -1), (1, -1, 1)]),
         ((0, 0, 1), [(1, -1, 1), (1, 1, 1), (-1, 1, 1), (-1, -1, 1)]), ((0, 0, -1), [(-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)])]
    for nrm, q in F:
        V = [Vector((x + a * sx, y + b * sy, z + cc * sz)) for a, b, cc in q]
        add_tri(g, V[0], V[1], V[2], nrm, nrm, nrm, col, col, col); add_tri(g, V[0], V[2], V[3], nrm, nrm, nrm, col, col, col)
def rbox(g, c, s, col, ry=0.0, rz=0.0):  # 돌린 상자 (책 기울이기 등)
    n0 = len(G.get(g, [])); box(g, (0, 0, 0), s, col); L = G[g]
    cz, sz_ = math.cos(rz), math.sin(rz); cy, sy_ = math.cos(ry), math.sin(ry)
    def R(v):
        v = Vector((v.x * cz - v.y * sz_, v.x * sz_ + v.y * cz, v.z)); return Vector((v.x * cy + v.z * sy_, v.y, -v.x * sy_ + v.z * cy))
    for i in range(n0, len(L)): p, nn, cc = L[i]; L[i] = (R(Vector(p)) + Vector(c), R(Vector(nn)), cc)

# ===================== 1 담쟁이 (벽을 타고 올라요) =====================
for x0 in [-11.0, -8.6, -5.2, 5.2, 8.6, 11.0]:
    pts = [(x0, 0.05, -2.62)]; x = x0
    for k in range(1, 7): x += random.uniform(-0.5, 0.5); pts.append((x, k * 1.05, -2.62 if abs(x0) > 3 else -4.12))
    if abs(x0) < 3: pts = [(p[0], p[1] * 0.62, p[2]) for p in pts]
    vine(1, pts, 48, 0.35, (0, 0, -1), x0)
for x0 in [-2.56, 2.56]:  # 탑 모서리
    pts = [(x0, 0.05, -4.1)] + [(x0 + random.uniform(-.15, .15), k * 1.6, -4.1) for k in range(1, 8)]
    vine(1, pts, 44, 0.25, (0, 0, -1), x0 + 9)

# ===================== 2 · 3 줄기 =====================
TR = [  # (아래 줄기 점들, 위 줄기 점들, 밑동 굵기, 위 굵기)
    ([(3.75, -0.4, -4.75), (3.95, 2.5, -4.4), (3.6, 5.5, -4.2)], [(3.6, 5.5, -4.2), (3.25, 8.5, -4.25), (3.0, 11.0, -4.3), (2.2, 13.3, -4.35), (0.9, 14.6, -4.4), (0.0, 14.9, -4.4)], 0.95, 0.55),
    ([(-3.75, -0.4, -4.75), (-3.95, 2.5, -4.4), (-3.6, 5.5, -4.2)], [(-3.6, 5.5, -4.2), (-3.25, 8.5, -4.25), (-3.0, 11.0, -4.3), (-2.2, 13.3, -4.35), (-0.9, 14.6, -4.4), (0.0, 14.9, -4.4)], 0.95, 0.55),
    ([(8.0, -0.4, -3.3), (8.05, 2.5, -3.15), (8.0, 5.2, -3.05)], [(8.0, 5.2, -3.05), (8.1, 7.0, -3.0), (8.3, 8.4, -2.6)], 0.55, 0.42),
    ([(-8.0, -0.4, -3.3), (-8.05, 2.5, -3.15), (-8.0, 5.2, -3.05)], [(-8.0, 5.2, -3.05), (-8.1, 7.0, -3.0), (-8.3, 8.4, -2.6)], 0.55, 0.42),
    ([(12.1, -0.4, -2.7), (12.15, 3.0, -2.5), (12.0, 5.5, -2.3)], [(12.0, 5.5, -2.3), (12.3, 7.4, -2.0), (12.6, 8.6, -1.2)], 0.72, 0.5),
    ([(-12.1, -0.4, -2.7), (-12.15, 3.0, -2.5), (-12.0, 5.5, -2.3)], [(-12.0, 5.5, -2.3), (-12.3, 7.4, -2.0), (-12.6, 8.6, -1.2)], 0.72, 0.5),
]
for i, (lo, hi, r0, r1) in enumerate(TR):
    tube(2, lo, r0, lerp(r0, r1, 0.45), seg=11, flare=0.9, rough=0.16, seed=i * 3.1, cap=False)
    tube(3, hi, lerp(r0, r1, 0.45), r1 * 0.55, seg=10, rough=0.14, seed=i * 2.3)
    bx, by, bz = lo[0]  # 뿌리
    for k in range(5):
        a = math.pi * (0.15 + 0.7 * k / 4) + random.uniform(-.15, .15); L = random.uniform(1.3, 2.2) * (1.2 if r0 > 0.8 else 0.9)
        dx, dz = math.cos(a), -math.sin(a)
        tube(2, [(bx + dx * r0 * 0.5, 0.55, bz + dz * r0 * 0.5), (bx + dx * (r0 + L * 0.5), 0.18, bz + dz * (r0 + L * 0.5)), (bx + dx * (r0 + L), -0.12, bz + dz * (r0 + L))], r0 * 0.36, 0.05, seg=6, rough=0.12, seed=k + i)
# 가지: 줄기 끝 → 지붕 위 잎 덩이
TIPS = []
BR = [
    ((3.1, 10.6, -4.3), [(4.8, 12.6, -2.2), (6.2, 13.4, 0.4)], 0.32), ((-3.1, 10.6, -4.3), [(-4.8, 12.6, -2.2), (-6.2, 13.4, 0.4)], 0.32),
    ((2.5, 12.7, -4.35), [(2.6, 14.6, -2.6), (2.2, 15.8, -0.6)], 0.26), ((-2.5, 12.7, -4.35), [(-2.6, 14.6, -2.6), (-2.2, 15.8, -0.6)], 0.26),
    ((0.0, 14.9, -4.4), [(0.0, 16.0, -3.0), (0.0, 16.6, -1.5)], 0.3),
    ((8.3, 8.4, -2.6), [(7.2, 10.0, -0.9), (6.2, 10.8, 1.2)], 0.26), ((8.3, 8.4, -2.6), [(9.6, 10.0, -0.6), (10.4, 10.7, 2.2)], 0.24),
    ((-8.3, 8.4, -2.6), [(-7.2, 10.0, -0.9), (-6.2, 10.8, 1.2)], 0.26), ((-8.3, 8.4, -2.6), [(-9.6, 10.0, -0.6), (-10.4, 10.7, 2.2)], 0.24),
    ((12.6, 8.6, -1.2), [(13.2, 9.8, 1.0), (13.1, 10.3, 3.6)], 0.26), ((-12.6, 8.6, -1.2), [(-13.2, 9.8, 1.0), (-13.1, 10.3, 3.6)], 0.26),
    ((12.6, 8.6, -1.2), [(11.6, 9.9, 0.8), (10.6, 10.4, 5.0)], 0.2), ((-12.6, 8.6, -1.2), [(-11.6, 9.9, 0.8), (-10.6, 10.4, 5.0)], 0.2),
]
for i, (s, rest, r) in enumerate(BR):
    tube(3, [s] + rest, r, r * 0.35, seg=7, rough=0.1, seed=i * 1.7); TIPS.append(rest[-1])
# 앞면 아치 가지 (창문 위로 휘어요)
for s in [1, -1]:
    for (x1, x2, top) in [(3.9, 8.0, 7.55), (8.0, 12.0, 7.45)]:
        pts = [(s * x1, 5.6, -3.15 if x1 > 4 else -4.0), (s * (x1 + (x2 - x1) * 0.25), 7.0, -2.95), (s * (x1 + x2) / 2, top, -2.9), (s * (x1 + (x2 - x1) * 0.75), 7.0, -2.95), (s * x2, 5.6, -3.05)]
        tube(3, pts, 0.24, 0.24, seg=7, rough=0.12, seed=x1 * s, cap=False)

# ===================== 4 · 6 잎 덩이 =====================
for i, t in enumerate(TIPS):
    lump(4, (t[0], t[1] + 0.6, t[2]), random.uniform(1.7, 2.2), seed=i * 1.3, sub=3)
for (x, y, z, r) in [(0, 17.0, -2.2, 2.3), (4.2, 11.2, -3.4, 1.4), (-4.2, 11.2, -3.4, 1.4)]:
    lump(4, (x, y, z), r, seed=x + y, sub=3)
FILL = []
for x in [-13.6, -10.6, -7.6, -4.6, -1.5, 1.5, 4.6, 7.6, 10.6, 13.6]:
    for z in [-1.6, 2.6, 6.4]:
        FILL.append((x + random.uniform(-.6, .6), 10.3 + random.uniform(-0.3, 1.3) + (1.6 if abs(x) < 3 else 0), z + random.uniform(-.6, .6)))
for i, p in enumerate(FILL): lump(6, p, random.uniform(1.8, 2.4), seed=40 + i * 0.7, sub=3 if p[2] < 5 else 2)
for s in [1, -1]:
    for x in [4.4, 5.9, 7.4, 8.9, 10.4, 11.9, 13.2]: lump(6, (s * x, 8.6 + random.uniform(-.2, .4), -2.4), random.uniform(1.1, 1.4), seed=x * s + 9, sub=2)
for (x, y, z, r) in [(0, 18.4, 0.2, 1.8), (2.6, 16.4, 1.6, 1.7), (-2.6, 16.4, 1.6, 1.7), (6, 7.9, -3.3, 0.9), (-6, 7.9, -3.3, 0.9), (10, 7.8, -3.1, 0.85), (-10, 7.8, -3.1, 0.85)]:
    lump(6, (x, y, z), r, seed=x * 2 + y, sub=2)
for s in [1, -1]:  # 처마에서 늘어진 덩굴
    for x in [4.6, 5.6, 6.9, 7.3, 9.0, 10.2, 11.0]:
        X = s * (x + random.uniform(-.2, .2)); L = random.uniform(1.0, 2.0)
        vine(6, [(X, 7.2, -2.95), (X + random.uniform(-.1, .1), 7.2 - L * 0.5, -2.98), (X + random.uniform(-.15, .15), 7.2 - L, -3.0)], 16, 0.12, (0, 0, -1), X, 0.16)

# ===================== 5 책장 구멍 · 꽃밭 =====================
BOOKC = [(0.85, 0.25, 0.22), (0.95, 0.70, 0.20), (0.25, 0.50, 0.80), (0.30, 0.65, 0.35), (0.65, 0.35, 0.70), (0.95, 0.55, 0.35), (0.92, 0.90, 0.82)]
def niche(cx, cy, cz, w=1.15, h=1.7):
    WD = (0.30, 0.18, 0.10)
    box(5, (cx, cy + h / 2, cz + 0.12), (w, h, 0.08), (0.16, 0.10, 0.06))  # 안쪽 벽
    arch = [(cx - w / 2, cy, cz)] + [(cx - w / 2 * math.cos(a), cy + h - w / 2 + w / 2 * math.sin(a), cz) for a in [0.0, 0.5, 1.0, 1.57, 2.14, 2.64, 3.14]] + [(cx + w / 2, cy, cz)]
    tube(5, arch, 0.1, 0.1, seg=6, rough=0.05, cap=False, col=WD)
    for k, sy in enumerate([cy + 0.05, cy + 0.6, cy + 1.12]):
        box(5, (cx, sy, cz + 0.02), (w, 0.06, 0.24), (0.55, 0.38, 0.22))
        x = cx - w / 2 + 0.08
        while x < cx + w / 2 - 0.1:
            bw = random.uniform(0.07, 0.12); bh = random.uniform(0.3, 0.42); c = random.choice(BOOKC)
            tilt = random.choice([0, 0, 0, 0.25]) if x < cx + w / 2 - 0.3 else 0
            rbox(5, (x + bw / 2, sy + 0.03 + bh / 2, cz + 0.02), (bw, bh, 0.2), c, rz=-tilt); x += bw + 0.012 + (0.06 if tilt else 0)
for (cx, cy, cz) in [(3.75, 0.55, -5.55), (-3.75, 0.55, -5.55), (8.0, 0.6, -3.88), (-8.0, 0.6, -3.88), (12.1, 0.7, -3.42), (-12.1, 0.7, -3.42)]:
    niche(cx, cy, cz, 1.05 if abs(cx) > 5 else 1.25, 1.65 if abs(cx) > 5 else 1.85)
FL = [(1.0, 0.55, 0.70), (1.0, 0.85, 0.30), (1.0, 1.0, 0.95), (0.75, 0.55, 0.95), (1.0, 0.45, 0.45)]
for s in [1, -1]:
    for k in range(16):
        x = s * random.uniform(5.0, 11.4); z = random.uniform(-5.6, -3.7)
        if abs(abs(x) - 8.0) < 0.9: continue
        lump(5, (x, 0.22, z), random.uniform(0.22, 0.34), sy=0.8, seed=k + s * 50, sub=1)
        c = random.choice(FL)
        for j in range(3): box(5, (x + random.uniform(-.25, .25), 0.48 + random.uniform(0, .12), z + random.uniform(-.2, .2)), (0.11, 0.08, 0.11), c)

# ===================== 7 책 등불 =====================
def lantern(x, y, z, L=0.7):
    box(7, (x, y + L / 2 + 0.25, z), (0.03, L, 0.03), (0.25, 0.2, 0.15))
    box(7, (x, y, z), (0.5, 0.42, 0.42), (1.0, 0.88, 0.55))
    box(7, (x, y + 0.24, z), (0.56, 0.06, 0.48), (0.55, 0.35, 0.18)); box(7, (x, y - 0.24, z), (0.56, 0.06, 0.48), (0.55, 0.35, 0.18))
    for s in [1, -1]:
        rbox(7, (x + s * 0.17, y + 0.36, z), (0.36, 0.03, 0.44), (1.0, 0.97, 0.88), rz=s * 0.35)
        rbox(7, (x + s * 0.18, y + 0.33, z), (0.38, 0.03, 0.46), (0.80, 0.22, 0.20), rz=s * 0.35)
for (x, y, z, L) in [(5.95, 6.15, -3.1, 0.75), (-5.95, 6.15, -3.1, 0.75), (10.0, 6.1, -3.05, 0.75), (-10.0, 6.1, -3.05, 0.75), (1.9, 13.65, -4.75, 0.55), (-1.9, 13.65, -4.75, 0.55), (4.9, 9.6, -3.7, 0.8), (-4.9, 9.6, -3.7, 0.8)]:
    lantern(x, y, z, L)

# ===================== 8 현판 · 펼친 책 · 이정표 =====================
box(8, (0, 11.25, -4.62), (4.5, 1.45, 0.16), (0.36, 0.22, 0.12))
box(8, (0, 11.25, -4.72), (4.2, 1.2, 0.06), (0.93, 0.84, 0.64))
for k in range(9):
    a = math.pi * k / 8; lump(8, (math.cos(a) * 2.3, 11.25 + math.sin(a) * 0.85 - 0.1, -4.7), 0.32, sy=0.6, seed=k * 3, sub=1)
for s in [1, -1]:  # 현판 위 펼친 책
    rbox(8, (s * 0.52, 12.32, -4.6), (1.0, 0.07, 0.75), (1.0, 0.98, 0.9), rz=s * 0.22)
    rbox(8, (s * 0.55, 12.27, -4.6), (1.06, 0.05, 0.8), (0.75, 0.25, 0.18), rz=s * 0.22)
SX, SZ = -13.9, -6.6
tube(8, [(SX, -0.1, SZ), (SX, 1.6, SZ), (SX, 3.3, SZ)], 0.12, 0.1, seg=7, rough=0.05, col=(0.45, 0.3, 0.17))
for k, y in enumerate([3.0, 2.45, 1.9, 1.35]):
    d = 1 if k % 2 == 0 else -1; cx = SX + d * 0.95
    box(8, (cx, y, SZ - 0.13), (1.9, 0.42, 0.08), (0.62, 0.44, 0.26))
    rbox(8, (cx + d * 0.98, y, SZ - 0.13), (0.3, 0.3, 0.08), (0.62, 0.44, 0.26), rz=math.pi / 4)

# ---------- 내보내기 ----------
Q = 1500; hdr = []; body = bytearray()
for g in sorted(G):
    L = G[g]; hdr.append([g, len(L)])
    for p, nn, c in L:
        nn = Vector(nn).normalized() if Vector(nn).length > 0 else Vector((0, 1, 0))
        body += struct.pack('<hhhbbbBBB', int(round(p[0] * Q)), int(round(p[1] * Q)), int(round(p[2] * Q)), int(round(nn.x * 127)), int(round(nn.y * 127)), int(round(nn.z * 127)), *[max(0, min(255, int(round(x * 255)))) for x in c])
h = json.dumps({'v': 1, 'q': Q, 'g': hdr}).encode(); h += b' ' * ((4 - len(h) % 4) % 4)
open(OUT, 'wb').write(struct.pack('<I', len(h)) + h + body)
print('school', hdr, sum(x[1] for x in hdr) // 3, 'tris', len(body) // 1024, 'KB')
