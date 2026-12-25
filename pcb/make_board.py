"""Build co2-monitor.kicad_pcb (rev 2). Run with KiCad's own python.exe."""
import math
import os
import re
import sys

import pcbnew
from pcbnew import B_Cu, B_SilkS, Edge_Cuts, F_Cu, F_SilkS, FromMM as mm, VECTOR2I

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import dims as D

LIB = os.path.expandvars(r"%LOCALAPPDATA%\Programs\KiCad\10.0\share\kicad\footprints")
OUT = os.path.join(HERE, "co2-monitor.kicad_pcb")
W, H = D.W, D.H
OX, OY = 60, 60

if os.path.exists(OUT):
    os.remove(OUT)
board = pcbnew.NewBoard(OUT)
nets = {}


def P(x, y):
    return VECTOR2I(mm(OX + x), mm(OY + y))


def net(name):
    if name not in nets:
        nets[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(nets[name])
    return nets[name]


def label(text, x, y, size=1.0, layer=F_SilkS, bold=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(P(x, y))
    t.SetTextSize(VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(max(0.15, size * (0.2 if bold else 0.15))))
    t.SetLayer(layer)
    t.SetMirrored(layer == B_SilkS)
    board.Add(t)


def shape(kind, layer, w, a, b, mid=None, fill=False):
    s = pcbnew.PCB_SHAPE(board, kind)
    if kind == pcbnew.SHAPE_T_ARC:
        s.SetArcGeometry(P(*a), P(*mid), P(*b))
    elif kind == pcbnew.SHAPE_T_CIRCLE:
        s.SetCenter(P(*a))
        s.SetEnd(P(*b))
    else:
        s.SetStart(P(*a))
        s.SetEnd(P(*b))
    s.SetLayer(layer)
    s.SetWidth(mm(w))
    s.SetFilled(fill)
    board.Add(s)


def line(x0, y0, x1, y1, layer=F_SilkS, w=0.15):
    shape(pcbnew.SHAPE_T_SEGMENT, layer, w, (x0, y0), (x1, y1))


def rbox(x0, y0, x1, y1, r, layer, w):
    k = r * (1 - 2 ** -0.5)
    line(x0 + r, y0, x1 - r, y0, layer, w)
    line(x1, y0 + r, x1, y1 - r, layer, w)
    line(x1 - r, y1, x0 + r, y1, layer, w)
    line(x0, y1 - r, x0, y0 + r, layer, w)
    for a, m, b in (((x0, y0 + r), (x0 + k, y0 + k), (x0 + r, y0)), ((x1 - r, y0), (x1 - k, y0 + k), (x1, y0 + r)),
                    ((x1, y1 - r), (x1 - k, y1 - k), (x1 - r, y1)), ((x0 + r, y1), (x0 + k, y1 - k), (x0, y1 - r))):
        shape(pcbnew.SHAPE_T_ARC, layer, w, a, b, m)


def ring(x, y, r, layer=F_SilkS, w=0.15, fill=False):
    shape(pcbnew.SHAPE_T_CIRCLE, layer, w, (x, y), (x + r, y), fill=fill)


def molecule(x, y, layer=F_SilkS):
    ring(x, y, 0.75, layer, 0.15, True)
    for s in (-1, 1):
        ring(x + s * 2.9, y, 0.95, layer, 0.2)
        for dy in (-0.3, 0.3):
            line(x + s * 0.95, y + dy, x + s * 1.75, y + dy, layer, 0.18)


def place(lib, name, ref, value, x, y, angle, pads, back=False):
    fp = pcbnew.FootprintLoad(os.path.join(LIB, lib + ".pretty"), name)
    fp.SetFPIDAsString(lib + ":" + name)
    return finish(fp, ref, value, x, y, angle, pads, back)


def finish(fp, ref, value, x, y, angle, pads, back=False):
    fp.SetReference(ref)
    fp.SetValue(value)
    board.Add(fp)
    fp.SetPosition(P(x, y))
    if back:
        fp.Flip(P(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(angle + 180 if back else angle)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    for pad in fp.Pads():
        if pad.GetNumber() in pads:
            pad.SetNet(net(pads[pad.GetNumber()]))
    return fp


def drop_silk(fp):
    for g in list(fp.GraphicalItems()):
        if g.GetLayer() in (F_SilkS, B_SilkS):
            fp.Delete(g)


def track(name, layer, w, *pts):
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(*a))
        t.SetEnd(P(*b))
        t.SetWidth(mm(w))
        t.SetLayer(layer)
        t.SetNet(net(name))
        board.Add(t)


def via(name, x, y, target=None):
    b = target or board
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(P(x, y))
    v.SetDrill(mm(0.3))
    v.SetWidth(mm(0.6))
    v.SetNet(b.FindNet(name) if target else net(name))
    b.Add(v)


rbox(0, 0, W, H, D.CORNER, Edge_Cuts, 0.1)
rbox(D.SLOT_X - D.SLOT_W / 2, D.SLOT_Y0, D.SLOT_X + D.SLOT_W / 2, D.SLOT_Y1, 0.75, Edge_Cuts, 0.1)

PX, PT = 2.5, D.PICO_Y + 1.61
PB = PT + 17.78
pico = {str(n): "GND" for n in (3, 8, 13, 18, 23, 28, 33, 38)}
pico.update({"1": "SDA0", "2": "SCL0", "11": "SDA1", "12": "SCL1", "25": "LED", "26": "BUZZER", "29": "BUTTON",
             "36": "+3V3"})
place("Module", "RaspberryPi_Pico_Common_THT", "U1", "Pico W", PX, PT, 90, pico, back=True)
HDR = ("Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical")
OX1 = D.OLED_X + 13.65 - 3.81
SX = D.SENS_X - 3.81
drop_silk(place(*HDR, "J1", "OLED SSD1306", OX1, D.OLED_PIN_Y, 90, {"1": "GND", "2": "+3V3", "3": "SCL1", "4": "SDA1"}))
drop_silk(place(*HDR, "J2", "SCD41", SX, D.SCD_PIN_Y, 90, {"1": "GND", "2": "+3V3", "3": "SCL0", "4": "SDA0"}))
drop_silk(place(*HDR, "J3", "BME280", SX, D.BME_PIN_Y, 90, {"1": "+3V3", "2": "GND", "3": "SCL0", "4": "SDA0"}, back=True))
RES, PWR = ("Resistor_SMD", "R_0603_1608Metric"), {"1": "+3V3", "2": "GND"}
C = D.COL_X
place("LED_THT", "LED_D5.0mm", "D1", "LED", C - 1.27, D.LED_Y, 0, {"1": "GND", "2": "LED_A"})
place(*RES, "R1", "330", 41.5, D.LED_Y, 180, {"1": "LED", "2": "LED_A"})
place(*RES, "R2", "100", 31.0, 26.7, 180, {"1": "BUZZER", "2": "BUZZER_P"})
place("Button_Switch_SMD", "SW_Push_1P1T_XKB_TS-1187A", "SW1", "SNOOZE", C, D.BUTTON_Y, 0, {"1": "BUTTON", "2": "GND"})
C1206 = ("Capacitor_SMD", "C_1206_3216Metric")
place(*C1206, "C1", "100uF", SX + 0.1, 35.5, 270, PWR)
place(*C1206, "C3", "100uF", SX + 5.0, 35.5, 270, PWR)
place("Capacitor_SMD", "C_0603_1608Metric", "C2", "100nF", SX + 2.54, 34.7, 270, PWR)
for ref, name, x in (("TP1", "+3V3", 59.65), ("TP2", "GND", SX + 2.54), ("TP3", "SCL0", SX + 5.08), ("TP4", "SDA0", SX + 7.62)):
    drop_silk(place("TestPoint", "TestPoint_Pad_D1.5mm", ref, name, x, 24, 0, {"1": name}, back=True))
for i, (x, y) in enumerate(D.HOLES, 1):
    place("MountingHole", "MountingHole_2.7mm_M2.5", "H%d" % i, "M2.5", x, y, 0, {})

bz = pcbnew.FOOTPRINT(board)
bz.SetFPIDAsString("co2:Buzzer_12mm_P5.0-7.6mm")
bz.SetAttributes(pcbnew.FP_THROUGH_HOLE)
for num, x, size, drill in (("1", 0, (1.9, 1.9), (1, 1)), ("2", 6.3, (4.5, 1.9), (3.6, 1))):
    p = pcbnew.PAD(bz)
    p.SetNumber(num)
    p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
    p.SetLayerSet(pcbnew.PAD.PTHMask())
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE if num == "1" else pcbnew.PAD_SHAPE_OVAL)
    p.SetSize(VECTOR2I(mm(size[0]), mm(size[1])))
    if num == "2":
        p.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG)
    p.SetDrillSize(VECTOR2I(mm(drill[0]), mm(drill[1])))
    p.SetPosition(VECTOR2I(mm(x), 0))
    bz.Add(p)
for layer, r, w in ((F_SilkS, 6.0, 0.15), (pcbnew.F_CrtYd, 6.25, 0.05)):
    c = pcbnew.PCB_SHAPE(bz, pcbnew.SHAPE_T_CIRCLE)
    c.SetCenter(VECTOR2I(mm(3.8), 0))
    c.SetEnd(VECTOR2I(mm(3.8 + r), 0))
    c.SetLayer(layer)
    c.SetWidth(mm(w))
    bz.Add(c)
finish(bz, "BZ1", "Buzzer", C - 3.8, D.BUZZER_Y, 0, {"1": "BUZZER_P", "2": "GND"})

VCC, SCL, SDA = SX + 2.54, SX + 5.08, SX + 7.62
BAR = 33.9
track("+3V3", F_Cu, 1.2, (12.66, PB), (12.66, 35.4), (15.26, 38), (54.9, 38), (59.4, BAR), (SX + 5, BAR))
track("+3V3", F_Cu, 1.2, (VCC, BAR), (VCC, D.SCD_PIN_Y))
track("+3V3", F_Cu, 0.8, (59.65, BAR), (59.65, 7.04), (SX, D.BME_PIN_Y))
via("+3V3", 59.65, 26)
track("+3V3", B_Cu, 0.5, (59.65, 26), (59.65, 24))
track("+3V3", F_Cu, 0.4, (12.66, PB), (13.93, PB - 1.27), (13.93, D.OLED_PIN_Y + 0.45), (OX1 + 2.54, D.OLED_PIN_Y))
track("SDA0", F_Cu, 0.3, (PX, PT), (PX, 8.5), (8.8, 2.2), (SDA - 0.7, 2.2), (SDA, 2.9), (SDA, D.BME_PIN_Y))
track("SDA0", B_Cu, 0.3, (SDA, D.BME_PIN_Y), (SDA, D.SCD_PIN_Y))
track("SCL0", B_Cu, 0.3, (5.04, PT), (5.04, 9.36), (9.6, 4.8), (55.4, 4.8), (58.6, 8), (SCL - 0.8, 8), (SCL, 8.8))
track("SCL0", B_Cu, 0.3, (SCL, D.BME_PIN_Y), (SCL, D.SCD_PIN_Y))
OS = OX1 + 5.08
track("SDA1", B_Cu, 0.3, (27.9, PT), (26.34, 9.55), (OS + 3.4, 9.55), (OS + 2.54, 8.69), (OS + 2.54, D.OLED_PIN_Y))
track("SCL1", F_Cu, 0.3, (30.44, PT), (28.88, 9.55), (OS + 0.86, 9.55), (OS, 8.69), (OS, D.OLED_PIN_Y))
track("LED", F_Cu, 0.3, (40.6, PB), (42.6, PB - 2), (42.6, 13.2), (41.87, 12.47), (41.87, 7.4), (42.325, D.LED_Y))
track("LED_A", F_Cu, 0.3, (40.675, D.LED_Y), (C + 1.27, D.LED_Y))
track("BUZZER", F_Cu, 0.3, (38.06, PB), (35.87, 26.7), (31.825, 26.7))
track("BUZZER_P", F_Cu, 0.3, (30.175, 26.7), (30.175, 22.625), (C - 3.8, D.BUZZER_Y))
BY = D.BUTTON_Y - 1.875
track("BUTTON", F_Cu, 0.3, (30.44, PB), (30.44, 29.6), (32.965, BY), (39.6, BY))
for layer in (F_Cu, B_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net("GND"))
    o = z.Outline()
    o.NewOutline()
    for x, y in ((0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)):
        o.Append(P(x, y))
    z.SetLocalClearance(mm(0.25))
    z.SetMinThickness(mm(0.25))
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.6))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)

for x, sx in ((D.OLED_X, 1), (D.OLED_X + D.OLED_S, -1)):
    for y, sy in ((D.OLED_Y, 1), (D.OLED_Y + D.OLED_S, -1)):
        line(x, y, x + 2.5 * sx, y)
        line(x, y, x, y + 2.5 * sy)
rbox(54.6, 8.0, 77.4, 32.8, 1.5, F_SilkS, 0.15)
label("OLED", OX1 + 3.81, 21, 1.6, bold=True)
label("SCD41", D.SENS_X, 17.5, 1.6, bold=True)
molecule(D.SENS_X, 21)
for i, n in enumerate(("GND", "VCC", "SCL", "SDA")):
    label(n, OX1 + i * 2.54, 6.35 - 1.0, 0.8)
    label(n, SX + i * 2.54, D.SCD_PIN_Y - 1.75, 0.8)
label("+", 40.2, 4.6, 0.9)
label("+", C - 3.8, 17.9, 0.9)
label("SNOOZE", C, 30.6, 0.8)
label("R1", 44.4, D.LED_Y, 0.8)
label("R2", 31, 24.9, 0.8)
label("C1", SX - 1.9, 35.6, 0.8)
label("C2", SX + 2.54, 37, 0.8)
label("C3", SX + 7, 35.6, 0.8)

rbox(D.SENS_X - 7.75, 3.0, D.SENS_X + 7.75, 18.4, 1.5, B_SilkS, 0.15)
label("BME280", D.SENS_X, 12, 1.4, B_SilkS, True)
for i, n in enumerate(("VIN", "GND", "SCL", "SDA")):
    label(n, SX + i * 2.54, 6.5, 0.8, B_SilkS)
for x, n in ((59.65, "3V3"), (SX + 2.54, "GND"), (SX + 5.08, "SCL"), (SX + 7.62, "SDA")):
    label(n, x, 22.3, 0.8, B_SilkS)
label("CO2 MONITOR", 26, 34.2, 1.6, B_SilkS, True)
label("rev 2", 39.5, 34.3, 1.0, B_SilkS)
molecule(47, 34.2, B_SilkS)

pcbnew.SaveBoard(OUT, board)
s = open(OUT, encoding="utf-8").read()
if "(stackup" not in s:
    s = re.sub(r"\(setup\b", '(setup\n\t\t(stackup\n\t\t\t(layer "F.SilkS" (type "Top Silk Screen") (color "White"))\n'
               '\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))\n'
               '\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))\n'
               '\t\t\t(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))\n'
               '\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))\n'
               '\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))\n'
               '\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))\n'
               '\t\t\t(copper_finish "ENIG")\n\t\t)', s, count=1)
    open(OUT, "w", encoding="utf-8").write(s)

board = pcbnew.LoadBoard(OUT)           # the zone filler only respects holes and edges on a loaded board
filler = pcbnew.ZONE_FILLER(board)
board.BuildConnectivity()
filler.Fill(board.Zones())
probe = [(0, 0)] + [(0.6 * math.cos(a * math.pi / 6), 0.6 * math.sin(a * math.pi / 6)) for a in range(12)]
zones = [(z, layer) for z in board.Zones() for layer in (F_Cu, B_Cu) if z.IsOnLayer(layer) and not z.GetIsRuleArea()]
stitch = []
for j in range(int(H / 2)):
    for i in range(int(W / 2)):
        x, y = 1 + 2 * i, 1 + 2 * j
        if all(math.hypot(x - a, y - b) >= 4.4 for a, b in stitch) and \
                all(z.HitTestFilledArea(layer, P(x + dx, y + dy)) for z, layer in zones for dx, dy in probe):
            stitch.append((x, y))
for x, y in stitch:
    via("GND", x, y, board)
board.BuildConnectivity()
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(OUT, board)
print("saved", OUT, "| stitching vias", len(stitch))
