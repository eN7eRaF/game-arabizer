#!/usr/bin/env python3
"""يبني unity-plugin/build/ArabizerGlyphs.bin: أطلس SDF جاهز للحروف العربية من Noto Sans Arabic (رخصة OFL).

لماذا؟ TextMeshPro قبل 1.4 (Unity 5 و2017) لا يستطيع بناء خط أثناء اللعب، وحزم الخطوط الجاهزة مرتبطة بنسخة TMP
التي بُنيت بها. الأطلس مجرد صورة وأرقام: تبني منه الإضافة خطاً بأي نسخة قديمة، بلا خط في النظام.

الصيغة (little-endian): "ARZGLYF1"، int32 عرض، ارتفاع، حشو، float32 ×7 (حجم، ارتفاع السطر، صعود، نزول، موضع
التسطير، سماكته، ارتفاع الحرف الكبير)، int32 عدد الحروف، ولكل حرف int32 رمزه وfloat32 ×7 (x, y من أعلى الصورة،
عرض، ارتفاع، xOffset، yOffset، التقدم)، ثم الصورة Alpha8 من الصف الأسفل إلى الأعلى (ترتيب Unity)."""
import os
import struct
import sys

import numpy as np
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt as edt

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(HERE, "unity-plugin", "fonts", "NotoSansArabic-Regular.ttf")
OUT = os.path.join(HERE, "unity-plugin", "build", "ArabizerGlyphs.bin")
W, H, SIZE, PAD, SS = 2048, 512, 56, 6, 8
CHARS = (list(range(0x20, 0x7F)) + [0xA0, 0xAB, 0xBB, 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026]
         + [0x60C, 0x61B, 0x61F, 0x640] + list(range(0x621, 0x63B)) + list(range(0x641, 0x653))
         + list(range(0x660, 0x66E)) + [0x67E, 0x686, 0x698, 0x6A9, 0x6AF, 0x6CC] + list(range(0x6F0, 0x6FA))
         + list(range(0xFB56, 0xFB5A)) + list(range(0xFB7A, 0xFB7E)) + [0xFB8A, 0xFB8B]
         + list(range(0xFB8E, 0xFB96)) + list(range(0xFBFC, 0xFC00)) + list(range(0xFE70, 0xFEFD)))


def main():
    tt = TTFont(FONT)
    cmap, gs, upm = tt.getBestCmap(), tt.getGlyphSet(), tt["head"].unitsPerEm
    k = SIZE / upm
    pil = ImageFont.truetype(FONT, SIZE * SS, layout_engine=ImageFont.Layout.BASIC)
    cells = []
    for cp in CHARS:
        if cp not in cmap:
            continue
        pen = BoundsPen(gs)
        gs[cmap[cp]].draw(pen)
        adv = gs[cmap[cp]].width * k
        if pen.bounds is None:
            cells.append((cp, 0, 0, 0, 0, adv, None))
            continue
        x0, y0, x1, y1 = (v * k for v in pen.bounds)
        gx, gt = int(np.floor(x0)), int(np.ceil(y1))
        w, h = int(np.ceil(x1)) - gx, gt - int(np.floor(y0))
        cw, ch = w + 2 * PAD, h + 2 * PAD
        im = Image.new("L", (cw * SS, ch * SS), 0)
        ImageDraw.Draw(im).text(((PAD - gx) * SS, (PAD + gt) * SS), chr(cp), font=pil, fill=255, anchor="ls")
        ink = np.asarray(im) > 127
        d = (edt(ink) - edt(~ink)) / SS
        d = d.reshape(ch, SS, cw, SS).mean(axis=(1, 3))
        a = np.clip(0.5 + d / (2.0 * (PAD + 1)), 0, 1)
        cells.append((cp, w, h, gx, gt, adv, np.round(a * 255).astype(np.uint8)))
    atlas = np.zeros((H, W), np.uint8)  # الصف 0 أعلى الصورة
    pos, x, y, row = {}, 0, 0, 0
    for c in sorted((c for c in cells if c[6] is not None), key=lambda c: -c[6].shape[0]):
        ch, cw = c[6].shape
        if x + cw > W:
            x, y, row = 0, y + row, 0
        if y + ch > H:
            sys.exit("الأطلس صغير")
        atlas[y:y + ch, x:x + cw] = c[6]
        pos[c[0]] = (x + PAD, y + PAD)
        x, row = x + cw, max(row, ch)
    hh, post, os2 = tt["hhea"], tt["post"], tt["OS/2"]
    out = [b"ARZGLYF1", struct.pack("<3i", W, H, PAD),
           struct.pack("<7f", SIZE, (hh.ascent - hh.descent + hh.lineGap) * k, hh.ascent * k, hh.descent * k,
                       post.underlinePosition * k, post.underlineThickness * k, getattr(os2, "sCapHeight", 714) * k),
           struct.pack("<i", len(cells))]
    for cp, w, h, gx, gt, adv, _ in cells:
        px, py = pos.get(cp, (0, 0))
        out.append(struct.pack("<i7f", cp, px, py, w, h, gx, gt, adv))
    out.append(atlas[::-1].tobytes())
    with open(OUT, "wb") as f:
        f.write(b"".join(out))
    print("%d حرف، آخر صف %d من %d ← %s" % (len(cells), y + row, H, OUT))


if __name__ == "__main__":
    main()
