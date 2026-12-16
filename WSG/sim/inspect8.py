from current import *
for skew in (1,4):
 emit(skew,255)
 p=Path('build/current.sv')
 s=p.read_text().replace('endmodule',"""reg [18:0] old_addr;
 always @(rom8.addr) begin
 if ($time>200 && state[7:4]==14 && !cp9)
 $display("at %0d ns U8 address %h -> %h old=%h new=%h",$time,old_addr,rom8.addr,rom8.rom[old_addr],rom8.rom[rom8.addr]);
 old_addr=rom8.addr;
 end
 endmodule""",1)
 Path('build/inspect8.sv').write_text(s)
 subprocess.run([suite/'bin/iverilog.exe','-g2012','-s','wsg10_tb','-Pwsg10_tb.BENCH=1','-o','build/inspect8.vvp','build/inspect8.sv','sim/wsg10_tb.sv'],env=env,check=True)
 print(skew,subprocess.run([suite/'bin/vvp.exe','build/inspect8.vvp'],env=env,capture_output=True,text=True).stdout[-450:])
emit(0,255)
b=Path('flash/U6_write.bin').read_bytes()
print(hex(b[0x8f3e]),hex(b[0xcf3e]))
