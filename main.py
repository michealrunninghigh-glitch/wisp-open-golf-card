#!/usr/bin/env python3
"""The Wisp Open golf card - drawn programmatically, stdlib only."""
import os, zlib, struct, math

W = H = 1024
SS = 2                      # supersample factor for anti-aliasing
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)

# palette
GREEN_D = (10, 46, 34)
GREEN   = (16, 74, 52)
GREEN_M = (24, 102, 70)
GREEN_L = (52, 148, 98)
CREAM   = (247, 241, 222)
CREAM_D = (238, 228, 199)
PAPER   = (252, 248, 235)
INK     = (22, 42, 34)
GOLD    = (201, 154, 62)
GOLD_L  = (232, 192, 106)
TEAL    = (94, 234, 212)
WHITE   = (255, 255, 255)

def blend(c, a):
    return c, a

def px(x, y, c, a=1.0):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        if a >= 1.0:
            buf[i], buf[i+1], buf[i+2] = c
        else:
            buf[i]   = int(buf[i]   * (1-a) + c[0] * a)
            buf[i+1] = int(buf[i+1] * (1-a) + c[1] * a)
            buf[i+2] = int(buf[i+2] * (1-a) + c[2] * a)

def span(y, x0, x1, c, a=1.0):
    """scanline span fill in supersampled coords"""
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0); x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    n = x1 - x0 + 1
    if a >= 1.0:
        buf[i:i+n*3] = bytes(c) * n
    else:
        for k in range(n):
            j = i + k * 3
            buf[j]   = int(buf[j]   * (1-a) + c[0] * a)
            buf[j+1] = int(buf[j+1] * (1-a) + c[1] * a)
            buf[j+2] = int(buf[j+2] * (1-a) + c[2] * a)

def rect(x, y, w, h, c, a=1.0):
    for yy in range(int(y*SS), int((y+h)*SS)):
        span(yy, int(x*SS), int((x+w)*SS)-1, c, a)

def rrect(x, y, w, h, r, c, a=1.0):
    x0, y0, x1, y1, rr = x*SS, y*SS, (x+w)*SS, (y+h)*SS, r*SS
    for yy in range(int(y0), int(y1)):
        dy = 0
        if yy < y0 + rr: dy = (y0 + rr) - yy
        elif yy > y1 - rr: dy = yy - (y1 - rr)
        inset = 0
        if dy > 0:
            inset = rr - math.sqrt(max(0.0, rr*rr - dy*dy))
        span(yy, int(x0+inset), int(x1-inset)-1, c, a)

def circle(cx, cy, r, c, a=1.0):
    cx, cy, r = cx*SS, cy*SS, r*SS
    for yy in range(int(cy-r), int(cy+r)+1):
        dy = yy - cy
        dx = math.sqrt(max(0.0, r*r - dy*dy))
        span(yy, int(cx-dx), int(cx+dx), c, a)

def ring(cx, cy, r, width, c, a=1.0):
    cx, cy, r, w = cx*SS, cy*SS, r*SS, width*SS
    ri = r - w
    for yy in range(int(cy-r), int(cy+r)+1):
        dy = yy - cy
        dxo = math.sqrt(max(0.0, r*r - dy*dy))
        if abs(dy) < ri:
            dxi = math.sqrt(max(0.0, ri*ri - dy*dy))
            span(yy, int(cx-dxo), int(cx-dxi), c, a)
            span(yy, int(cx+dxi), int(cx+dxo), c, a)
        else:
            span(yy, int(cx-dxo), int(cx+dxo), c, a)

def line(x0, y0, x1, y1, width, c, a=1.0):
    dist = math.hypot(x1-x0, y1-y0)
    steps = max(2, int(dist * SS * 1.1))
    r = width / 2.0
    for s in range(steps + 1):
        t = s / steps
        circle(x0 + (x1-x0)*t, y0 + (y1-y0)*t, r, c, a)

def poly(points, c, a=1.0):
    """scanline polygon fill (design coords)"""
    pts = [(x*SS, y*SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys))+1):
        nodes = []
        for i in range(len(pts)):
            x0, y0 = pts[i]; x1, y1 = pts[(i+1) % len(pts)]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes)-1, 2):
            span(yy, int(nodes[i]), int(nodes[i+1]), c, a)

# ---- stroke font: glyphs as polylines on a 10 x 14 grid (y down) ----
G = {
'A': [[(0,14),(5,0),(10,14)],[(2.2,9.5),(7.8,9.5)]],
'B': [[(1,0),(1,14)],[(1,0),(6.5,0),(8.5,2),(8.5,5),(6.5,7),(1,7)],[(6.5,7),(9,9),(9,12),(6.8,14),(1,14)]],
'C': [[(9,2.5),(6.5,0.3),(3.5,0.3),(1,3),(1,11),(3.5,13.7),(6.5,13.7),(9,11.5)]],
'D': [[(1,0),(1,14)],[(1,0),(5.5,0),(9,3.5),(9,10.5),(5.5,14),(1,14)]],
'E': [[(9,0),(1,0),(1,14),(9,14)],[(1,7),(7.5,7)]],
'F': [[(9,0),(1,0),(1,14)],[(1,7),(7.5,7)]],
'G': [[(9,2.5),(6.5,0.3),(3.5,0.3),(1,3),(1,11),(3.5,13.7),(7,13.7),(9,11),(9,8),(5.5,8)]],
'H': [[(1,0),(1,14)],[(9,0),(9,14)],[(1,7),(9,7)]],
'I': [[(5,0),(5,14)],[(2,0),(8,0)],[(2,14),(8,14)]],
'J': [[(9,0),(9,11),(6.5,13.7),(3,13.7),(1,11.5)]],
'K': [[(1,0),(1,14)],[(9,0),(1.5,7.5)],[(3.2,5.8),(9,14)]],
'L': [[(1,0),(1,14),(9,14)]],
'M': [[(0.5,14),(0.5,0),(5,8),(9.5,0),(9.5,14)]],
'N': [[(1,14),(1,0),(9,14),(9,0)]],
'O': [[(3.5,0.3),(6.5,0.3),(9,3),(9,11),(6.5,13.7),(3.5,13.7),(1,11),(1,3),(3.5,0.3)]],
'P': [[(1,14),(1,0),(6.5,0),(9,2.2),(9,5.5),(6.5,7.5),(1,7.5)]],
'Q': [[(3.5,0.3),(6.5,0.3),(9,3),(9,11),(6.5,13.7),(3.5,13.7),(1,11),(1,3),(3.5,0.3)],[(6,10),(9.5,14.5)]],
'R': [[(1,14),(1,0),(6.5,0),(9,2.2),(9,5.5),(6.5,7.5),(1,7.5)],[(5.5,7.5),(9.5,14)]],
'S': [[(8.8,2.5),(6,0.3),(3.2,0.5),(1.2,3),(2,6),(8,8.2),(8.8,11),(6.5,13.7),(3,13.7),(1,11.5)]],
'T': [[(0.5,0),(9.5,0)],[(5,0),(5,14)]],
'U': [[(1,0),(1,10.5),(3.5,13.7),(6.5,13.7),(9,10.5),(9,0)]],
'V': [[(0.5,0),(5,14),(9.5,0)]],
'W': [[(0,0),(2.5,14),(5,4.5),(7.5,14),(10,0)]],
'X': [[(1,0),(9,14)],[(9,0),(1,14)]],
'Y': [[(0.5,0),(5,6.5),(9.5,0)],[(5,6.5),(5,14)]],
'Z': [[(1,0),(9,0),(1,14),(9,14)]],
'0': [[(3.5,0.3),(6.5,0.3),(8.8,3),(8.8,11),(6.5,13.7),(3.5,13.7),(1.2,11),(1.2,3),(3.5,0.3)]],
'1': [[(2.5,3),(5.5,0),(5.5,14)],[(2,14),(8.5,14)]],
'2': [[(1.5,3),(3.5,0.3),(6.8,0.3),(8.8,3),(8.5,6),(1.2,14),(9,14)]],
'3': [[(1.8,2.2),(4,0.3),(7,0.5),(8.8,3),(7,6.5),(4.5,7)],[(4.5,7),(7.2,7.8),(8.8,10.5),(7,13.7),(3.5,13.7),(1.5,11.5)]],
'4': [[(6.5,14),(6.5,0),(0.8,9.5),(9.5,9.5)]],
'5': [[(8.8,0),(2,0),(1.8,6),(5,5.2),(8.5,7),(8.8,11),(6.5,13.7),(3,13.7),(1.2,11.5)]],
'6': [[(8.5,2.5),(5.5,0.3),(2.5,3),(1.2,8),(2,12),(4.5,13.8),(7.5,13.5),(8.8,10.8),(7.5,7.8),(4.5,7.5),(1.4,9.5)]],
'7': [[(1,0),(9,0),(4.5,14)]],
'8': [[(3.5,0.3),(6.5,0.3),(8.5,2.5),(6.8,6.8),(3.2,6.8),(1.5,2.5),(3.5,0.3)],[(3.2,6.8),(1.2,10.5),(3.5,13.7),(6.5,13.7),(8.8,10.5),(6.8,6.8)]],
'9': [[(1.5,11.5),(4.5,13.7),(7.5,11),(8.8,6),(8,2),(5.5,0.2),(2.5,0.5),(1.2,3.2),(2.5,6.2),(5.5,6.5),(8.6,4.5)]],
',': [[(5.2,11.8),(4.4,14.2)]],
'.': [[(5,13.8),(5.01,13.8)]],
'-': [[(2,7),(8,7)]],
'/': [[(8.5,0),(1.5,14)]],
'(': [[(7,0),(4,3),(4,11),(7,14)]],
')': [[(3,0),(6,3),(6,11),(3,14)]],
'&': [[(8.5,11),(3,4.5),(3.5,1.5),(6,0.5),(7.5,2.5),(2,9),(2.5,12.5),(5,13.8),(9,10)]],
"'": [[(5,0),(4.5,3.5)]],
' ': [],
}
ADV = {',': 5.5, '.': 5.5, ' ': 6.0, 'I': 9.0, "'": 5.0}

def text_w(s, size, tracking=0.0):
    u = size / 14.0
    return sum((ADV.get(ch, 11.5)) * u + tracking for ch in s) - tracking

def text(s, x, y, size, c, weight=None, tracking=0.0, align='left', a=1.0):
    """y = top of cap height"""
    if weight is None:
        weight = max(1.6, size * 0.115)
    u = size / 14.0
    if align == 'center':
        x -= text_w(s, size, tracking) / 2
    elif align == 'right':
        x -= text_w(s, size, tracking)
    cx = x
    for ch in s:
        wgt = weight * 0.55 if ch in ',.' else weight
        for stroke in G.get(ch, []):
            pts = [(cx + gx*u, y + gy*u) for gx, gy in stroke]
            for i in range(len(pts)-1):
                line(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1], wgt, c, a)
        cx += ADV.get(ch, 11.5) * u + tracking
    return cx

# ---------------- scene ----------------
# background: deep green vertical gradient
for yy in range(SH):
    t = yy / SH
    c = tuple(int(GREEN_D[i] + (GREEN[i]-GREEN_D[i]) * (1-t)) for i in range(3))
    span(yy, 0, SW-1, c)

# mowing stripes (diagonal, subtle)
for k in range(-4, 14):
    if k % 2 == 0:
        poly([(k*140, 0), (k*140+70, 0), (k*140+70-260, 1024), (k*140-260, 1024)],
             GREEN_M, a=0.16)

# contour rings bottom-left / top-right
for r in (90, 150, 215, 285):
    ring(30, 1010, r, 2.2, TEAL, a=0.13)
    ring(1000, 16, r, 2.2, GOLD_L, a=0.10)

# card shadow + cream panel
rrect(70, 66, 884, 900, 34, (4, 26, 18), a=0.55)
rrect(64, 56, 896, 900, 34, CREAM)
rrect(80, 72, 864, 868, 26, CREAM)
# inner gold rule (4 thin rects)
rect(80, 72, 864, 2.4, GOLD); rect(80, 937.6, 864, 2.4, GOLD)
rect(80, 72, 2.4, 868, GOLD); rect(941.6, 72, 2.4, 868, GOLD)

# header
text("THE WISP OPEN", 512, 104, 74, INK, weight=8.6, tracking=3, align='center')
text("GOLF CARD", 512, 192, 30, GREEN_M, weight=3.8, tracking=14, align='center')
# gold rules flanking subtitle
line(196, 207, 330, 207, 2.4, GOLD)
line(694, 207, 828, 207, 2.4, GOLD)

# flag left of the title, clear of the lettering
line(112, 118, 112, 176, 3.4, INK)
poly([(112, 120), (148, 129), (112, 140)], GOLD)
circle(112, 180, 5, GREEN_M)

# player row
text("PLAYER", 118, 236, 19, GOLD, weight=2.7, tracking=6)
text("MUSE", 116, 264, 60, INK, weight=7.4, tracking=2)
# holes badge right
rrect(688, 246, 218, 82, 16, GREEN)
text("10 OF 10", 797, 256, 33, CREAM, weight=4.3, tracking=1, align='center')
text("HOLES SOLVED", 797, 298, 15, GOLD_L, weight=2.0, tracking=2.4, align='center')
# the wisp itself: a glowing spirit hovering over a little green, centre stage
def ellipse(cx, cy, rx, ry, c, a=1.0):
    for yy in range(int((cy-ry)*SS), int((cy+ry)*SS)+1):
        dy = (yy/SS - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1 - dy*dy))
        span(yy, int((cx-dx)*SS), int((cx+dx)*SS), c, a)

ellipse(512, 334, 118, 17, GREEN_M, a=0.85)
ellipse(512, 330, 118, 15, GREEN_L, a=0.55)
line(596, 282, 596, 332, 3.0, INK)
poly([(596, 284), (628, 292), (596, 301)], GOLD)
circle(596, 334, 4.5, GREEN_D)
# dotted trail curling in from the left
for i in range(16):
    t = i / 15
    circle(372 + 92*t, 318 - 52*t + 16*math.sin(t*5.2), 1.6 + 2.2*t,
           (38, 176, 150), a=0.30 + 0.55*t)
# teardrop flame body, layered glow
def flame(cx, cy, w, h, c, a):
    pts = []
    for i in range(41):
        t = i / 40 * 2 * math.pi
        # teardrop: pinch the top, sway it right
        px_ = math.sin(t) * w * (0.72 + 0.28 * math.cos(t))
        py_ = -math.cos(t) * h
        sway = max(0.0, -py_ / h) ** 2 * w * 0.55
        pts.append((cx + px_ + sway, cy + py_))
    poly(pts, c, a=a)
flame(512, 276, 58, 64, TEAL, 0.20)
flame(512, 278, 46, 55, (45, 196, 168), 0.78)
flame(512, 285, 33, 43, (140, 240, 218), 0.95)
flame(512, 294, 19, 28, (235, 255, 250), 1.0)
circle(500, 292, 4.0, INK)
circle(524, 292, 4.0, INK)
for i in range(9):  # smile
    t = i / 8
    ang = math.pi * (0.15 + 0.7 * t)
    circle(512 + 9*math.cos(ang), 299 + 7*math.sin(ang), 1.9, INK)
circle(484, 303, 5.5, GOLD_L, a=0.55)
circle(540, 303, 5.5, GOLD_L, a=0.55)
for sx, sy, sr in ((448, 252, 3.2), (578, 240, 2.6), (560, 316, 2.2), (462, 306, 2.2)):
    line(sx-sr*2.2, sy, sx+sr*2.2, sy, 2.0, GOLD, a=0.8)
    line(sx, sy-sr*2.2, sx, sy+sr*2.2, 2.0, GOLD, a=0.8)
line(118, 352, 906, 352, 2.2, CREAM_D)

HOLES = [
    (1, "ADD WHAT YOU CAN", 108, 170),
    (2, "FIZZ BY THE RULES", 182, 234),
    (3, "LETTER COUNT", 164, 227),
    (4, "LOOK AND SAY", 184, 250),
    (5, "ROMAN SUM", 332, 406),
    (6, "NUMBER SPIRAL", 212, 238),
    (7, "GAME OF LIFE", 356, 511),
    (8, "PRIME FACTORS", 192, 315),
    (9, "THE WAY OUT", 428, 596),
    (10, "THE CALCULATOR", 376, 593),
]
COLX = [110, 532]
CELLW, CELLH, GAPY = 382, 84, 12
TOP = 368
for idx, (num, name, byts, par) in enumerate(HOLES):
    col, row = divmod(idx, 5)
    x = COLX[col]; y = TOP + row * (CELLH + GAPY)
    rrect(x+2, y+3, CELLW, CELLH, 14, CREAM_D)
    rrect(x, y, CELLW, CELLH, 14, PAPER)
    # hole number disc
    circle(x+40, y+CELLH/2, 27, GREEN_M if byts < par else GOLD)
    text(str(num), x+40, y+CELLH/2-15, 30, WHITE, weight=4.2, align='center')
    nsize = 19.5
    while text_w(name, nsize, 0.6) > 212 and nsize > 14:
        nsize -= 0.5
    text(name, x+82, y+14, nsize, INK, weight=2.7, tracking=0.6)
    text(str(byts), x+82, y+40, 36, GREEN, weight=5.0)
    bw = text_w(str(byts), 36)
    text("BYTES", x+90+bw, y+56, 16, GOLD, weight=2.2, tracking=2)
    text("PAR " + str(par), x+CELLW-18, y+50, 17, (128, 122, 96),
         weight=2.3, tracking=1, align='right')
    text("-" + str(par - byts), x+CELLW-18, y+13, 18, (172, 124, 38),
         weight=2.6, tracking=0.5, align='right')

# footer total band
fy = TOP + 5*(CELLH+GAPY) + 6
rrect(110, fy, 804, 92, 16, GREEN_D)
text("TOTAL", 150, fy+12, 18, GOLD_L, weight=2.6, tracking=6)
text("2,534", 148, fy+36, 44, CREAM, weight=6.0)
tw = text_w("2,534", 44)
text("BYTES", 158+tw, fy+58, 17, GOLD_L, weight=2.3, tracking=3)
text("1,006 UNDER PAR", 874, fy+16, 35, GOLD_L, weight=4.7, align='right')
text("BYTES ARE STROKES", 874, fy+60, 15.5, TEAL, weight=2.0, tracking=4, align='right')

# ---------------- output: downsample + PNG ----------------
out = bytearray(W * H * 3)
for y in range(H):
    r0 = (2*y) * SW * 3
    r1 = (2*y+1) * SW * 3
    o = y * W * 3
    for x in range(W):
        i0 = r0 + 6*x; i1 = r1 + 6*x; j = o + 3*x
        out[j]   = (buf[i0]   + buf[i0+3] + buf[i1]   + buf[i1+3] + 2) >> 2
        out[j+1] = (buf[i0+1] + buf[i0+4] + buf[i1+1] + buf[i1+4] + 2) >> 2
        out[j+2] = (buf[i0+2] + buf[i0+5] + buf[i1+2] + buf[i1+5] + 2) >> 2

def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))

raw = bytearray()
stride = W * 3
for y in range(H):
    raw.append(0)
    raw += out[y*stride:(y+1)*stride]
png = (b"\x89PNG\r\n\x1a\n" +
       chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
       chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
       chunk(b"IEND", b""))

outdir = os.environ["MAKEFUN_OUTPUT_DIR"]
os.makedirs(outdir, exist_ok=True)
with open(os.path.join(outdir, "entry.png"), "wb") as f:
    f.write(png)
print("wrote", len(png), "bytes")
