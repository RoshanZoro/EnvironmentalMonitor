"""Housing for the CO2 monitor: front, back and button. Run with a Python that has cadquery."""
import math
import os
import sys

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import dims as D

PICO_WH = os.path.expandvars(r"%LOCALAPPDATA%\Programs\KiCad\10.0\share\kicad\3dmodels\Module.3dshapes"
                             r"\RaspberryPi_Pico_WH.step")
PIN_TRIM = 1.5                               # Pico pins are cut to this height on the front
GAP, WALL = 0.4, 2.0
Z_TOP, PLATE = 12.8, 1.8                    # outer face and thickness of the front
Z_IN = Z_TOP - PLATE
Z_SEAM = -D.T
Z_FLOOR, FLOOR = Z_SEAM - 8.5, 2.0
Z_BOT = Z_FLOOR - FLOOR
CX, CY = D.W / 2, D.H / 2
IW, IH = D.W + 2 * GAP, D.H + 2 * GAP
OW, OH = IW + 2 * WALL, IH + 2 * WALL
GLASS = D.OLED_LIFT + D.OLED_THICK
SCREW_SEAT = Z_SEAM - 4.4                   # M2.5 x 12: 4.4 plastic + 1.6 board + 6 in the post


def block(x0, x1, y0, y1, z0, z1, r=0):
    b = cq.Workplane("XY", origin=((x0 + x1) / 2, -(y0 + y1) / 2, z0)).rect(x1 - x0, y1 - y0).extrude(z1 - z0)
    return b.edges("|Z").fillet(r) if r else b


def rod(x, y, d, z0, z1):
    return cq.Workplane("XY", origin=(x, -y, z0)).circle(d / 2).extrude(z1 - z0)


def rounded(w, h, r, z0, z1):
    return block(CX - w / 2, CX + w / 2, CY - h / 2, CY + h / 2, z0, z1, r)


def round_grille(x, y, radius, pitch, width, z0, z1):
    out = None
    n = int(radius // pitch)
    for i in range(-n, n + 1):
        dx = i * pitch
        half = math.sqrt(max(0, radius ** 2 - dx ** 2))
        if half < 2:
            continue
        s = cq.Workplane("XY", origin=(x + dx, -y, z0)).slot2D(2 * half, width, 90).extrude(z1 - z0)
        out = s if out is None else out.union(s)
    return out


def wall_slots(xs, z0, z1, width=1.8):
    out = None
    for x in xs:
        s = block(x - width / 2, x + width / 2, -10, D.H + 10, z0, z1)
        out = s if out is None else out.union(s)
    return out


R_OUT, R_IN = D.CORNER + GAP + WALL, D.CORNER + GAP
SENS_VENTS = (59, 63, 67, 71)
PX0, PX1 = D.SLOT_X - 0.5, D.SLOT_X + 0.5


def make_front():
    f = rounded(OW, OH, R_OUT, Z_SEAM, Z_TOP).faces(">Z").edges().fillet(1.6)
    f = f.cut(rounded(IW, IH, R_IN, Z_SEAM, Z_IN))
    f = f.cut(rounded(IW + 2.2, IH + 2.2, R_IN + 1.1, Z_SEAM, Z_SEAM + 2.2))
    for x, y in D.HOLES:
        f = f.union(rod(x, y, 5.6, 0, Z_IN + 0.5))
    vx, vy, vw, vh = D.OLED_VIEW
    f = f.union(block(D.OLED_X + 0.4, D.OLED_X + D.OLED_S - 0.4, D.OLED_Y + 4.3, D.OLED_Y + 22.0, GLASS + 0.15, Z_IN + 0.5))
    f = f.union(block(-GAP - 0.5, D.OLED_X - 0.25, D.OLED_Y + 3, D.OLED_Y + 24, GLASS - 2.2, Z_IN + 0.5))
    f = f.union(block(D.OLED_X + D.OLED_S + 0.25, D.OLED_X + D.OLED_S + 1.05, D.OLED_Y + 3, D.OLED_Y + 24, GLASS - 2.2, Z_IN + 0.5))
    straight = GLASS + 1.4
    f = f.cut(block(vx - vw / 2, vx + vw / 2, vy - vh / 2, vy + vh / 2, GLASS, straight + 0.01, 0.6))
    f = f.cut(cq.Workplane("XY", origin=(vx, -vy, straight)).rect(vw, vh)
              .workplane(offset=Z_TOP - straight + 0.01).rect(vw + 5.0, vh + 5.0).loft(ruled=True))
    f = f.cut(rod(D.COL_X, D.LED_Y, 5.3, 0, 20))
    f = f.cut(rod(D.COL_X, D.BUZZER_Y, 1.6, Z_IN - 1, 20))
    for n, r in ((6, 2.6), (12, 5.0)):
        for i in range(n):
            a = 2 * math.pi * i / n
            f = f.cut(rod(D.COL_X + r * math.cos(a), D.BUZZER_Y + r * math.sin(a), 1.6, Z_IN - 1, 20))
    f = f.union(rod(D.COL_X, D.BUTTON_Y, 10.6, 7.0, Z_IN + 0.3).cut(rod(D.COL_X, D.BUTTON_Y, 9.0, 6.9, 12)))
    f = f.cut(rod(D.COL_X, D.BUTTON_Y, 7.4, Z_IN - 1, 20))
    f = f.union(block(PX0, PX1, -GAP - 0.5, D.H + GAP + 0.5, 0.5, Z_IN + 0.5))
    f = f.union(block(PX0, PX1, D.SLOT_Y0 + 0.5, D.SLOT_Y1 - 0.5, Z_SEAM, 1))
    f = f.cut(round_grille(D.SENS_X, 20.4, 11.4, 2.6, 1.6, Z_IN - 1, 20))
    f = f.cut(wall_slots(SENS_VENTS, 3.0, 9.4))
    return f


def make_back():
    b = rounded(OW, OH, R_OUT, Z_BOT, Z_SEAM).faces("<Z").edges().fillet(1.6)
    b = b.cut(rounded(IW, IH, R_IN, Z_FLOOR, 5))
    b = b.union(rounded(IW + 1.8, IH + 1.8, R_IN + 0.9, Z_SEAM - 1.5, Z_SEAM + 2.0).cut(
        rounded(IW, IH, R_IN, -20, 5)))
    for x, y in D.HOLES:
        b = b.union(rod(x, y, 6.6, Z_FLOOR - 0.5, Z_SEAM - 0.05))
    for x, y in D.HOLES:
        b = b.cut(rod(x, y, 2.9, -20, 5)).cut(rod(x, y, 4.9, -20, SCREW_SEAT))
    b = b.union(block(PX0, PX1, -GAP - 0.5, D.H + GAP + 0.5, Z_FLOOR - 0.5, Z_SEAM - 0.1))
    usb_z = Z_SEAM - D.PICO_LIFT - 2.35
    b = b.cut(cq.Workplane("YZ", origin=(-10, -CY, usb_z)).rect(12.0, 8.0).extrude(11).edges("|X").fillet(1.5))
    b = b.cut(rod(*D.PICO_BOOTSEL, 3.0, -20, Z_FLOOR + 0.1))
    for y in (24.0, 27.0, 30.0):
        b = b.cut(cq.Workplane("XY", origin=(28, -y, -20)).slot2D(30, 1.6, 0).extrude(20 + Z_FLOOR + 0.1))
    b = b.cut(round_grille(D.SENS_X, 13.0, 8.6, 2.8, 1.6, -20, Z_FLOOR + 0.1))
    b = b.cut(wall_slots(SENS_VENTS, Z_FLOOR + 1.2, Z_SEAM - 2.2))
    b = b.cut(wall_slots(range(14, 48, 4), Z_FLOOR + 1.2, Z_SEAM - 2.2))
    return b


def make_button():
    c = rod(D.COL_X, D.BUTTON_Y, 7.0, 9.6, Z_TOP + 0.7).faces(">Z").edges().fillet(0.6)
    return c.union(rod(D.COL_X, D.BUTTON_Y, 8.6, 9.6, 10.8)).union(rod(D.COL_X, D.BUTTON_Y, 4.0, D.BUTTON_H + 0.1, 9.7))


def make_spacer():
    x0, x1, y0, y1 = D.OLED_X + 0.3, D.OLED_X + 27.0, 12.5, D.OLED_Y + 27.0
    s = block(x0, x1, y0, y1, 0, D.OLED_LIFT, 1.0).cut(block(x0 + 1.8, x1 - 1.8, y0 + 1.8, y1 - 1.8, -1, 10, 0.5))
    row = D.PICO_Y + 19.39
    return s.cut(block(0, 40, row - 1.3, row + 1.3, -1, 2.3)).cut(
        block(x0 + 1.8, x1 - 1.8, 0, y0 + 5, D.OLED_LIFT - 1.6, 10))


def make_parts():
    """Real part envelopes, for the fit check and the pictures."""
    pcb = rounded(D.W, D.H, D.CORNER, -D.T, 0).cut(block(
        D.SLOT_X - D.SLOT_W / 2, D.SLOT_X + D.SLOT_W / 2, D.SLOT_Y0, D.SLOT_Y1, -5, 5, 0.75))
    for x, y in D.HOLES:
        pcb = pcb.cut(rod(x, y, 2.7, -5, 5))
    ox, oy, s = D.OLED_X, D.OLED_Y, D.OLED_S
    pz = Z_SEAM - D.PICO_LIFT
    pico = cq.importers.importStep(PICO_WH).rotate((0, 0, 0), (1, -1, 0), 180).translate(
        (D.PICO_X + D.PICO_L / 2, -CY, Z_SEAM))
    q = pico.val().BoundingBox()
    print("Pico WH model: x %.2f..%.2f  z %.2f..%.2f" % (q.xmin, q.xmax, q.zmin, q.zmax))
    pico = pico.intersect(block(-5, 60, -5, 45, -20, PIN_TRIM))
    scd_y1 = D.SCD_PIN_Y + 1.5
    half = D.SCD_MAX_W / 2
    return {
        "pcb": pcb,
        "oled": block(ox, ox + s, oy, oy + s, D.OLED_LIFT, D.OLED_LIFT + 1.0),
        "oled_glass": block(ox + 0.3, ox + 27.0, oy + 4.02, oy + 23.28, D.OLED_LIFT + 1.0, GLASS),
        "oled_back": block(ox + 3, ox + 24, oy + 4, oy + 22, D.OLED_LIFT - 1.5, D.OLED_LIFT),
        "pins_oled": block(ox + 9, ox + 18.3, oy + 1.25, oy + 2.05, -D.T, D.OLED_LIFT + 2.0),
        "led": rod(D.COL_X, D.LED_Y, 5.0, 5.2, 13.3).union(rod(D.COL_X, D.LED_Y, 5.8, 4.6, 5.6)),
        "buzzer": rod(D.COL_X, D.BUZZER_Y, D.BUZZER_D, 0, D.BUZZER_H),
        "button_switch": block(D.COL_X - 3.4, D.COL_X + 3.4, D.BUTTON_Y - 2.6, D.BUTTON_Y + 2.6, 0, D.BUTTON_H),
        "scd_board": block(D.SENS_X - half, D.SENS_X + half, scd_y1 - D.SCD_MAX, scd_y1, 2.54, 4.14),
        "scd_sensor": block(D.SENS_X - 5.05, D.SENS_X + 5.05, 14.5, 24.6, 4.14, D.SCD_TOP),
        "caps": block(61, 69, 33.0, 37.7, 0, 1.8),
        "bme_board": block(D.SENS_X - 7.5, D.SENS_X + 7.5, D.BME_PIN_Y - 1.5, D.BME_PIN_Y - 1.5 + D.BME_MAX, pz - 1.6, pz),
        "bme_sensor": block(D.SENS_X - 1.25, D.SENS_X + 1.25, 12, 14.5, pz - 2.6, pz - 1.6),
        "pico": pico,
    }


def make_screws():
    out = None
    for x, y in D.HOLES:
        s = rod(x, y, 2.05, SCREW_SEAT, SCREW_SEAT + 12).union(rod(x, y, 4.5, SCREW_SEAT - 1.8, SCREW_SEAT))
        out = s if out is None else out.union(s)
    return out


if __name__ == "__main__":
    front, back, button, spacer = make_front(), make_back(), make_button(), make_spacer()
    pilots = None
    for x, y in D.HOLES:
        front = front.cut(rod(x, y, 2.1, -1, 7.5))
    shells = {"front": front, "back": back, "button": button, "spacer": spacer}
    parts = make_parts()
    parts["screws"] = make_screws()
    parts["usb_plug"] = block(-12, -0.3, CY - 5.3, CY + 5.3, Z_SEAM - D.PICO_LIFT - 5.85, Z_SEAM - D.PICO_LIFT + 1.15)
    bad = 0

    def clash(a, b, na, nb):
        global bad
        v = a.intersect(b)
        vol = sum(s.Volume() for s in v.solids().vals())
        if vol > 0.01:
            q = v.val().BoundingBox()
            bad += 1
            print("CLASH %s / %s  %.2f mm3  x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (
                na, nb, vol, q.xmin, q.xmax, -q.ymax, -q.ymin, q.zmin, q.zmax))

    for n, s in shells.items():
        for m, p in parts.items():
            clash(s, p, n, m)
    clash(front, back, "front", "back")
    clash(front, button, "front", "button")
    clash(front, spacer, "front", "spacer")
    names = [n for n in parts if n not in ("pcb", "screws", "usb_plug", "pins_oled")]
    base = parts["pcb"]
    for x in [2.5 + 2.54 * i for i in range(20)]:
        for y in (D.PICO_Y + 1.61, D.PICO_Y + 19.39):
            base = base.cut(rod(x, y, 1.02, -5, 5))
    clash(base, parts["pico"], "drilled pcb", "pico")
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            clash(parts[a], parts[b], a, b)
    clash(parts["pcb"], parts["screws"], "pcb", "screws")
    for n, s in shells.items():
        q = s.val().BoundingBox()
        solids = s.solids().vals()
        print("%-7s %.1f x %.1f x %.1f mm  solids %d  valid %s  %.1f cm3" % (
            n, q.xlen, q.ylen, q.zlen, len(solids), all(x.isValid() for x in solids), sum(x.Volume() for x in solids) / 1000))
    print("assembled %.1f x %.1f x %.1f mm | clashes %d" % (OW, OH, Z_TOP - Z_BOT, bad))
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    flip = {"front": (180, Z_TOP), "back": (0, -Z_BOT), "button": (0, -D.BUTTON_H - 0.1), "spacer": (180, D.OLED_LIFT)}
    for n, s in shells.items():
        cq.exporters.export(s, os.path.join(HERE, n + ".step"))
        ang, dz = flip[n]
        p = s.translate((-CX, CY, 0)).rotate((0, 0, 0), (1, 0, 0), ang).translate((0, 0, dz))
        cq.exporters.export(p, os.path.join(HERE, n + ".stl"), tolerance=0.02, angularTolerance=0.1)
        cq.exporters.export(s, os.path.join(HERE, "models", n + ".stl"), tolerance=0.02, angularTolerance=0.1)
    for n, s in parts.items():
        cq.exporters.export(s, os.path.join(HERE, "models", n + ".stl"), tolerance=0.02, angularTolerance=0.1)
