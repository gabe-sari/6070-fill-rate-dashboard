import struct, zlib, os, sys

ICONS_DIR = r'C:\Users\gsarina\Documents\puppy_workspace\rdc-fillrate-dashboard\browser-extension\icons'
os.makedirs(ICONS_DIR, exist_ok=True)

def make_png(size):
    w = h = size
    bg = (0, 83, 226, 255)
    fw = (255, 255, 255, 255)
    tr = (0, 0, 0, 0)
    cx, cy = w / 2.0, h / 2.0
    r_outer = w / 2.0 - 0.5
    paw_r   = w / 8.0
    toes = [(0.0, 0.08), (-0.35, -0.50), (0.0, -0.63), (0.35, -0.50)]

    def in_dot(px, py, ox, oy, rad):
        dx = px - (cx + ox * w / 2.0)
        dy = py - (cy + oy * h / 2.0)
        return dx*dx + dy*dy <= rad*rad

    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            dx, dy = x - cx, y - cy
            if dx*dx + dy*dy > r_outer*r_outer:
                row += bytearray(tr)
                continue
            paw = False
            for i, (ox, oy) in enumerate(toes):
                r = paw_r if i == 0 else paw_r * 0.55
                if in_dot(x, y, ox, oy, r):
                    paw = True
                    break
            row += bytearray(fw if paw else bg)
        rows.append(bytes(row))

    def chunk(tag, data):
        c = zlib.crc32(tag + data) & 0xffffffff
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', c)

    raw = b''.join(b'\x00' + r for r in rows)
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 6))
            + chunk(b'IEND', b''))

for sz in [16, 48, 128]:
    path = os.path.join(ICONS_DIR, f'icon{sz}.png')
    data = make_png(sz)
    with open(path, 'wb') as f:
        f.write(data)
    print(f'OK  icon{sz}.png  ({len(data)} bytes)', flush=True)

print('Done!', flush=True)
