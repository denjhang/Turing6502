"""Signal list for the breadboard build. All arrays are LSB first."""
import csv
from pathlib import Path
from collections import Counter
rows=[]
def group(u,port,signals,role='in'):
    for i,n in enumerate(signals.split()):
        name=port.replace('*',str(i))
        rows.append([u,name,n,role])
def octal(u,clk,en,d,q,kind='OE#'):
    assert len(d.split())==len(q.split())==8
    group(u,'LE' if u.startswith('U0') else 'CP',clk)
    group(u,kind,en)
    group(u,'D*',d)
    group(u,'Q*',q,'out')
def rom(u,a,d):
    assert len(a.split())==19 and len(d.split())==8
    group(u,'A*',a)
    group(u,'DQ*',d,'out')
    group(u,'WE#','+5V')
    for pin in ('OE#','CE#'): group(u,pin,'GND')
def word(prefix,n=8):
    return ' '.join(prefix+str(i) for i in range(n))
s1=word('S1_')
s2=word('S2_')
slot=word('S',4)
data=word('DQ')
cmd=word('CMD',7)
acc='SUM0 SUM1 SUM2 SUM3 CARRY PREV'
state=slot+' MARK DRIVE# WE# OE#'
octal('U0a','+5V','GND',word('C'),word('BUS',5)+' NC NC NC')
octal('U0b','+5V','GND','D4 D5 D6 D7 GND GND GND GND','A0 WR# RUN CS# NC NC NC NC')
octal('U1A','CLK','GND','BUS0 BUS1 BUS2 BUS3 BUS4 A0 CS# WR#',s1)
octal('U1B','CLK','GND',s1,s2)
rom('U2',f'{s2} {word("CMD",5)} {slot} MARK OE#',word('HOST',7)+' NC')
rom('U3',state+' SYNC_RUN# '+word('CMD',5)+' S2_4 S2_5 S2_6 S2_7 S2_0',word('NEXT'))
octal('U4A','CLK','GND',word('HOST',7)+' RUN',cmd+' SYNC_RUN#')
octal('U4B','CLK','GND',word('NEXT'),state)
group('U5','A*',slot+' GND'*11)
group('U5','IO*',data,'io')
for pin in ('OE#','WE#'): group('U5',pin,pin)
group('U5','CE#','GND')
rom('U6',data+' '+word('S2_',4)+' CMD5 CMD6 CARRY '+slot,word('WB'))
rom('U7',data+' PREV SUM0 SUM1 SUM2 SUM3 CARRY '+slot+' GND',word('RES',6)+' NC NC')
octal('U8A','OE#','DRIVE#',word('WB'),data)
octal('U8B','OE#','GND',word('RES',5)+' SUM3 GND GND',acc+' NC NC')
octal('U9','OE#','RES5',word('RES',4)+' DQ4 DQ5 DQ6 DQ7',word('WAVE',4)+' '+word('VOL',4),'E#')
octal('U11','CMD6','GND',data,word('RB'))
group('U12','A*',word('C'),'io')
group('U12','B*',word('RB'))
group('U12','DIR','GND')
group('U12','OE#','D3')
for u,prefix,src,out,fb in [('W9','WAVE','+5V','WREF','GND'),('W10','VOL','WREF','IOUT','RFB')]:
    group(u,'DB*','GND '*4+word(prefix,4))
    for p in ('CS#','WR#','OUT2'):group(u,p,'GND')
    group(u,'REF',src)
    group(u,'OUT1',out,'out')
    group(u,'RFB',fb,'io')
drivers=Counter(n for u,p,n,r in rows if r=='out' and n!='NC')
assert max(drivers.values())==1
for u,p,n,r in rows:
    if r=='in' and n not in ('CLK','GND','+5V',*'C0 C1 C2 C3 C4 C5 C6 C7 D3 D4 D5 D6 D7'.split()):
        assert n in drivers,n
assert len({(u,p) for u,p,n,r in rows})==len(rows)
with Path(__file__).with_name('nets.csv').open('w',newline='',encoding='utf-8-sig') as f:
    csv.writer(f).writerows([['device','signal','net','direction'],*rows])
print(len(rows),'logic signal connections, supply pins and analog network excluded')
