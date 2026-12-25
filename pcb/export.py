"""Write everything needed to order: python export.py"""
import csv, os, pathlib, shutil, subprocess, zipfile
cli = os.path.expandvars(r"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\kicad-cli.exe")
board = "co2-monitor.kicad_pcb"
os.chdir(pathlib.Path(__file__).parent)
LCSC = {"R1": ("330R", "0603", "C23138"), "R2": ("100R", "0603", "C22775"), "C1": ("100uF 6.3V", "1206", "C15008"),
        "C3": ("100uF 6.3V", "1206", "C15008"), "C2": ("100nF 50V", "0603", "C14663"),
        "SW1": ("TS-1187A-B-A-B", "SW-SMD-4P 5.1x5.1", "C318884")}


def pcb(*a):
    subprocess.run([cli, "pcb", *a, board], check=True, stdout=subprocess.DEVNULL)


shutil.rmtree("gerbers", ignore_errors=True)
pcb("export", "gerbers", "-o", "gerbers/", "--subtract-soldermask", "-l",
    "F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.SilkS,B.SilkS,Edge.Cuts")
pcb("export", "drill", "-o", "gerbers/", "--excellon-separate-th")
with zipfile.ZipFile("co2-monitor-gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(pathlib.Path("gerbers").iterdir()):
        z.write(f, f.name)
pcb("export", "pos", "--format", "csv", "--units", "mm", "--side", "front", "-o", "pos.csv")
rows = {r["Ref"]: r for r in csv.DictReader(open("pos.csv"))}
os.remove("pos.csv")
with open("jlc-cpl.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for ref in LCSC:
        w.writerow([ref, rows[ref]["PosX"], rows[ref]["PosY"], "Top", "%g" % (float(rows[ref]["Rot"]) % 360)])
groups = {}
for ref, part in LCSC.items():
    groups.setdefault(part, []).append(ref)
with open("jlc-bom.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for (value, fp, num), refs in groups.items():
        w.writerow([value, ",".join(refs), fp, num])
pcb("export", "pdf", "-o", "template-1to1.pdf", "-l", "F.SilkS,F.Mask,Edge.Cuts", "--mode-single", "--black-and-white")
for side in ("top", "bottom"):
    pcb("render", "-o", "board-%s.png" % side, "--side", side, "-w", "1800", "--height", "1300")
