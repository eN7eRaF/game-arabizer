#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يرسم أيقونة البرنامج وصور Steam من العلامة نفسها التي في الشريط الجانبي («ع» داكنة على مربع ذهبي).

    QT_QPA_PLATFORM=offscreen python3 tools/make_icons.py <مجلد خطوط IBM Plex Sans Arabic: Light.ttf و SemiBold.ttf>

يكتب: src/update/icons.py (الصورة المضمّنة)، icon.ico، AppIcon.icns، و steam-art/. بعده: python3 tools/build.py.
وارفع APP_ICON_VER في src/update/icons.py ليُحدَّث الاختصار عند المستخدمين."""
import base64
import os
import re
import sys
import textwrap
import zipfile

from PySide6 import QtCore, QtGui, QtWidgets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG, TEXT, MUTED, GOLD = "#191B20", "#EEEDEA", "#9197A3", "#D7B46A"
Qt = QtCore.Qt


def canvas(w, h, fill=None):
    im = QtGui.QImage(w, h, QtGui.QImage.Format.Format_ARGB32)
    im.fill(QtGui.QColor(fill) if fill else Qt.GlobalColor.transparent)
    p = QtGui.QPainter(im)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    return im, p


def mark(p, x, y, s, semi):
    """المربع الذهبي وزواياه 30% من ضلعه، وحرف العين في وسطه البصري (بحدوده الفعلية لا بخط السطر)."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QtGui.QColor(GOLD))
    p.drawRoundedRect(QtCore.QRectF(x, y, s, s), s * 0.27, s * 0.27)
    f = QtGui.QFont(semi)
    f.setWeight(QtGui.QFont.Weight.DemiBold)
    f.setPixelSize(400)
    path = QtGui.QPainterPath()
    path.addText(0, 0, f, "ع")
    b = path.boundingRect()
    k = s * 0.62 / b.height()
    t = QtGui.QTransform()
    t.translate(x + s / 2, y + s / 2)
    t.scale(k, k)
    t.translate(-b.center().x(), -b.center().y())
    p.setBrush(QtGui.QColor(BG))
    p.drawPath(t.map(path))


def text(p, rect, s, fam, px, col, weight=QtGui.QFont.Weight.Light, al=Qt.AlignmentFlag.AlignCenter):
    f = QtGui.QFont(fam)
    f.setWeight(weight)
    f.setPixelSize(px)
    p.setFont(f)
    p.setPen(QtGui.QColor(col))
    p.drawText(rect, int(al), s)
    p.setPen(Qt.PenStyle.NoPen)


def line(p, x, y, w, h=3, ratio=0.72):
    """خط التقدّم الرفيع، العنصر المتكرر في كل الشاشات."""
    p.setBrush(QtGui.QColor("#2E3139"))
    p.drawRoundedRect(QtCore.QRectF(x, y, w, h), h / 2, h / 2)
    p.setBrush(QtGui.QColor(GOLD))
    p.drawRoundedRect(QtCore.QRectF(x + w * (1 - ratio), y, w * ratio, h), h / 2, h / 2)


def png(im):
    ba = QtCore.QByteArray()
    buf = QtCore.QBuffer(ba)
    buf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    im.save(buf, "PNG")
    return bytes(ba)


def main(fonts):
    app = QtWidgets.QApplication([])
    fam = {n: QtGui.QFontDatabase.applicationFontFamilies(QtGui.QFontDatabase.addApplicationFont(
        os.path.join(fonts, n + ".ttf")))[0] for n in ("Light", "SemiBold")}
    semi, light = fam["SemiBold"], fam["Light"]

    def icon(sz, pad=0.0):
        im, p = canvas(sz, sz)
        mark(p, sz * pad, sz * pad, sz * (1 - 2 * pad), semi)
        p.end()
        return im
    sys.path.insert(0, ROOT)
    ns = {}
    src_path = os.path.join(ROOT, "src", "update", "icons.py")
    src = open(src_path, encoding="utf-8").read()
    exec(compile("import os,re,sys\n" + src, src_path, "exec"), ns)  # نفس كاتب ico و icns الذي يعمل عند المستخدم
    b64 = "\n".join(textwrap.wrap(base64.b64encode(png(icon(512))).decode(), 80))
    src = re.sub(r'(APP_ICON_PNG_B64 = """\n).*?(\n""")', lambda m: m.group(1) + b64 + m.group(2), src, flags=re.S)
    open(src_path, "w", encoding="utf-8").write(src)
    ico = ns["_ico_from_pngs"]({s: png(icon(s)) for s in (16, 24, 32, 48, 64, 128, 256)})
    open(os.path.join(ROOT, "icon.ico"), "wb").write(ico)
    open(os.path.join(ROOT, "Game Arabizer.app/Contents/Resources/AppIcon.icns"), "wb").write(
        ns["_icns_from_pngs"]({s: png(icon(s, 0.0975)) for s in (128, 256, 512, 1024)}))  # هامش أيقونات الماك

    art = os.path.join(ROOT, "steam-art")
    out = {"icon_256.png": png(icon(256)), "icon_512.png": png(icon(512)), "icon.ico": ico}
    im, p = canvas(600, 900, BG)
    mark(p, 200, 250, 200, semi)
    text(p, QtCore.QRectF(0, 500, 600, 90), "معرّب الألعاب", light, 62, TEXT)
    line(p, 180, 630, 240)
    text(p, QtCore.QRectF(0, 660, 600, 40), "ألعابك بالعربية", light, 26, MUTED)
    p.end()
    out["grid_portrait_600x900.png"] = png(im)
    im, p = canvas(920, 430, BG)
    mark(p, 640, 125, 180, semi)
    al = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    text(p, QtCore.QRectF(60, 125, 540, 90), "معرّب الألعاب", light, 72, TEXT, al=al)
    line(p, 340, 240, 260)
    text(p, QtCore.QRectF(60, 258, 540, 44), "ألعابك بالعربية", light, 28, MUTED, al=al)
    p.end()
    out["grid_wide_920x430.png"] = png(im)
    im, p = canvas(1920, 620, BG)  # الشعار يوضع فوقها في Steam: الخلفية هادئة بخط واحد
    line(p, 0, 612, 1920, 8, 0.64)
    p.end()
    out["hero_1920x620.png"] = png(im)
    im, p = canvas(1039, 323)
    mark(p, 779, 40, 243, semi)
    text(p, QtCore.QRectF(0, 40, 730, 243), "معرّب الألعاب", light, 116, TEXT, al=al)
    p.end()
    out["logo_transparent.png"] = png(im)
    for n, data in out.items():
        open(os.path.join(art, n), "wb").write(data)
    with zipfile.ZipFile(os.path.join(art, "GameArabizer-SteamArt.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(out):
            z.writestr(n, out[n])
    print("كُتبت الأيقونة وصور Steam")
    del app


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
