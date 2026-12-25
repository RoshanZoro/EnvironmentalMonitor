import re, pcbnew
b=pcbnew.LoadBoard('co2-monitor.kicad_pcb')
mm=pcbnew.ToMM
src=open('../co2.py',encoding='utf-8').read()
gp={k:int(re.search(p,src).group(1)) for k,p in {'SCL0':r'i2c = I2C\(0, scl=Pin\((\d+)','SDA0':r'i2c = I2C\(0, scl=Pin\(\d+\), sda=Pin\((\d+)','SCL1':r'SoftI2C\(scl=Pin\((\d+)','SDA1':r'SoftI2C\(scl=Pin\(\d+\), sda=Pin\((\d+)','LED':r'led = PWM\(Pin\((\d+)','BUZZER':r'buzzer = PWM\(Pin\((\d+)','BUTTON':r'snooze_btn = Pin\((\d+)'}.items()}
PIN={0:1,1:2,2:4,3:5,4:6,5:7,6:9,7:10,8:11,9:12,10:14,11:15,12:16,13:17,14:19,15:20,16:21,17:22,18:24,19:25,20:26,21:27,22:29,26:31,27:32,28:34}
u=b.FindFootprintByReference('U1'); pads={}
for p in u.Pads(): pads.setdefault(p.GetNumber(),p)
for n,g in gp.items():
    got=pads[str(PIN[g])].GetNetname(); print(n,'code GP%d = Pico pin %d -> board net %s'%(g,PIN[g],got),'OK' if got==n else 'WRONG')
print('pin 36',pads['36'].GetNetname(),'| pin 38',pads['38'].GetNetname())
want={'J1':'GND +3V3 SCL1 SDA1','J2':'GND +3V3 SCL0 SDA0','J3':'+3V3 GND SCL0 SDA0'}
for r,w in want.items():
    ps=sorted(b.FindFootprintByReference(r).Pads(),key=lambda p:p.GetPosition().x)
    got=' '.join(p.GetNetname() for p in ps); print(r,'left to right:',got,'OK' if got==w else 'WRONG')
for r in ('D1','SW1','R1','R2','C1','C2','C3','BZ1'): print(r,{p.GetNumber():p.GetNetname() for p in b.FindFootprintByReference(r).Pads()})
for z in u.Zones():
    if 'Antenna' in z.GetZoneName():
        o=z.Outline(); bb=o.BBox(); print('antenna keepout x %.1f..%.1f y %.1f..%.1f'%tuple(v-60 for v in (mm(bb.GetLeft()),mm(bb.GetRight()),mm(bb.GetTop()),mm(bb.GetBottom()))))
        c=bb.Centre(); hits=sum(1 for q in b.Zones() for l in (pcbnew.F_Cu,pcbnew.B_Cu) if q.IsOnLayer(l) and q.HitTestFilledArea(l,c)); print('pour at antenna centre:',hits)
        print('tracks in keepout:',[t.GetNetname() for t in b.GetTracks() if o.Collide(t.GetStart()) or o.Collide(t.GetEnd())])
for q in b.Zones():
    for l in (pcbnew.F_Cu,pcbnew.B_Cu):
        if q.IsOnLayer(l): print('pour',b.GetLayerName(l),'area mm2 %.0f'%(q.GetFilledArea()/1e12),'pieces',q.GetFilledPolysList(l).OutlineCount())
bb=b.GetBoardEdgesBoundingBox(); print('board %.1f x %.1f mm'%(mm(bb.GetWidth()),mm(bb.GetHeight())))

import math
from collections import deque
j=[p for p in b.FindFootprintByReference('J2').Pads() if p.GetNetname()=='+3V3'][0].GetPosition()
for r in ('C1','C2','C3'):
    q=[p for p in b.FindFootprintByReference(r).Pads() if p.GetNetname()=='+3V3'][0].GetPosition()
    print(r,'cap to pin %.1f mm'%mm(math.hypot(q.x-j.x,q.y-j.y)))
hdr=[p for f in b.GetFootprints() for p in f.Pads()]
bad=[(t.GetNetname(),p.GetParentFootprint().GetReference()) for t in b.GetTracks() if t.GetClass()=='PCB_VIA' for p in hdr if p.GetAttribute()==pcbnew.PAD_ATTRIB_SMD and p.HitTest(t.GetPosition(),t.GetWidth(pcbnew.F_Cu)//2)]
print('vias touching SMD pads:',bad)
print('GND vias:',sum(1 for t in b.GetTracks() if t.GetClass()=='PCB_VIA' and t.GetNetname()=='GND'))
R=0.0175e-3/0.035
seg=[t for t in b.GetTracks() if t.GetClass()=='PCB_TRACK' and t.GetNetname()=='+3V3' and mm(t.GetWidth())>=1.1]
ohm=sum(R*mm(t.GetLength())/mm(t.GetWidth()) for t in seg)
print('3V3 feed %.1f mohm, drop at 205 mA %.1f mV'%(ohm*1000,ohm*205))

u=pads
print('Pico pin 1 at %.1f,%.1f  pin 40 at %.1f,%.1f'%tuple(mm(c)-60 for n in ('1','40') for c in (u[n].GetPosition().x,u[n].GetPosition().y)))
import math
ang=lambda f:b.FindFootprintByReference(f).GetSide() if hasattr(b.FindFootprintByReference(f),'GetSide') else b.FindFootprintByReference(f).IsFlipped()
print('back side:',[f.GetReference() for f in b.GetFootprints() if f.IsFlipped()])
