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
    group(u,'CP',clk)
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
s1='D0 D1 D2 D3 D4 A0 /CS /WR'
s2=s1
slot=word('S',4)
data=word('DQ')
cmd=word('CMD',7)
acc='SUM0 SUM1 SUM2 SUM3 CARRY PREV'
state=slot+' MARK DRIVE# WE# OE#'
octal('U1A','CLK','GND','C0 C1 C2 C3 C4 A0 CS# WR#',s1)
rom('U2',f'{s2} {word("CMD",5)} {slot} MARK OE#',word('HOST',7)+' DAC_EN#')
rom('U3',state+' SYNC_RST#'+' GND'*10,word('NEXT'))
octal('U4A','CLK','GND',word('HOST',7)+' RST#',cmd+' SYNC_RST#')
octal('U4B','CLK','GND',word('NEXT'),state)
group('U5','A*',slot+' GND'*11)
group('U5','IO*',data,'io')
for pin in ('OE#','WE#'): group('U5',pin,pin)
group('U5','CE#','GND')
rom('U6',data+' '+word('D',4)+' CMD5 CMD6 CARRY '+slot,word('WB'))
rom('U7',data+' PREV SUM0 SUM1 SUM2 SUM3 CARRY '+slot+' GND',word('RES'))
octal('U8A','OE#','DRIVE#',word('WB'),data)
octal('U8B','OE#','GND',word('RES',5)+' SUM3 GND GND',acc+' NC NC')
octal('U9','OE#','DAC_EN#',word('RES'),word('DAC'),'E#')
octal('U11','CMD6','GND',data,word('RB'))
group('U12','A*',word('C'),'io')
group('U12','B*',word('RB'))
group('U12','DIR','GND')
group('U12','OE#','D3')
group('W9','DB*',word('DAC'))
for p in ('CS#','WR#','OUT2'):group('W9',p,'GND')
group('W9','REF','DAC_V','out')
group('W9','OUT1','VREF25')
group('W9','RFB','NC','io')
physical={'FT': 'U1', 'U1A': 'U2', 'U2': 'U3', 'U4A': 'U4', 'U3': 'U5', 'U4B': 'U6', 'U5': 'U7', 'U6': 'U8', 'U8A': 'U9', 'U11': 'U10', 'U12': 'U11', 'U7': 'U12', 'U8B': 'U13', 'U9': 'U14', 'W9': 'U15', 'CU1A': 'C1', 'CU2': 'C2', 'CU4A': 'C3', 'CX1': 'C4', 'CU3': 'C5', 'CU4B': 'C6', 'CU5': 'C7', 'CU6': 'C8', 'CU8A': 'C9', 'CU11': 'C10', 'CU12': 'C11', 'CU7': 'C12', 'CU8B': 'C13', 'CU9': 'C14', 'CW9': 'C15'}
mcu_nets={'D3': '3V3_/RD', 'A0': '3V3_A0', 'WR#': '3V3_/WR', 'RST#': '3V3_/RST', 'CS#': '3V3_/CS', 'C0': '3V3_D0', 'C1': '3V3_D1', 'C2': '3V3_D2', 'C3': '3V3_D3', 'C4': '3V3_D4', 'C5': '3V3_D5', 'C6': '3V3_D6', 'C7': '3V3_D7'}
rows=[[physical[u.upper()],p,(n if (u=='U1A' and r=='out') or (u=='U2' and n in s1.split()) or (u=='U6' and n in s1.split()) else mcu_nets.get(n,n)),r] for u,p,n,r in rows]
drivers=Counter(n for u,p,n,r in rows if r=='out' and n!='NC')
assert max(drivers.values())==1
for u,p,n,r in rows:
    if r=='in' and n not in ('CLK','GND','+5V','VREF25',*mcu_nets.values()):
        assert n in drivers,n
assert len({(u,p) for u,p,n,r in rows})==len(rows)
with Path(__file__).with_name('nets.csv').open('w',newline='',encoding='utf-8-sig') as f:
    csv.writer(f).writerows([['device','signal','net','direction'],*rows])
print(len(rows),'logic signal connections, supply pins and analog network excluded')
