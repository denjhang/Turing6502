// WSG10 connection model. All Boolean functions live in sockets U2,U3,U6,U7.
// U15 (TLC7524) uses DB7..0. The analog chain is outside this RTL.
`timescale 1ns/1ps
module wsg10 #(parameter AA=70, RAM_NS=70, CQ=9)(
    input wire clk, rst_n, cs_n, wr_n, a0, input wire [4:0] d,
    output wire [7:0] dac,
    input wire rd_n, output wire [7:0] read_bus
);
    wire [7:0] s2,cmd,cmd_d,state,state_d,dq,write_d,result,acc;
    wire [3:0] slot=state[3:0];
    wire oe_n=state[7], we_n=state[6], drive_n=state[5];
    // U2 and U4 use HCT inputs directly. No transparent buffers.
    wire ba=a0,bw=wr_n,bc=cs_n,br=rst_n;
    reg [7:0] wrq=8'h00; // arbitrary power-on seed, no reset pin
    always @(posedge clk) wrq<=#(CQ) {bw,bc,ba,d};
    assign #3 s2=wrq;
    sst_read #("flash/U2_host.bin",AA) U2({oe_n,state[4],slot,cmd[4:0],s2},cmd_d);
    // Use the spare U4A bit to sample reset before changing the sequencer page.
    sst_read #("flash/U3_seq.bin",AA) U3({10'b0,cmd[7],state},state_d);
    wide374 #(CQ) U4(clk,clk,1'b0,1'b0,{br,cmd_d[6:0]},state_d,cmd,state);
    packed_ram #(RAM_NS) U5(slot,oe_n,we_n,dq);
    // U10 captures at T0 -> T1. Only drive the return bus after host release.
    // CMD6 also pulses on an L write, always request a fresh capture before RD#.
    reg [7:0] snapshot;
    always @(posedge cmd[6]) snapshot<=#(CQ+3) dq;
    // U10 CD74HCT374E always enabled into U11 LVC245 (3V3, DIR=0, B -> A).
    assign #(15,15,15) read_bus=rd_n ? 8'hzz : snapshot;
    sst_read #("flash/U6_write.bin",AA) U6({slot,acc[4],cmd[6:5],s2[3:0],dq},write_d);
    sst_read #("flash/U7_voice.bin",AA) U7({1'b0,slot,acc[4],acc[3:0],acc[5],dq},result);
    // 1L.6D saves the previous sum's MSB. Capture before SRAM releases DQ.
    wide374 #(CQ) U8(oe_n,oe_n,drive_n,1'b0,write_d,
                     {2'b00,acc[3],result[4:0]},dq,acc);
    edge377 U9(.Clk(oe_n),.Enable_bar(cmd_d[7]),
             .D(result),.Q(dac));
endmodule

// Capture pins on the edge. Delay Q only, never the sampling instant.
module edge377(input wire Clk,Enable_bar,input wire [7:0] D,output reg [7:0] Q);
    always @(posedge Clk) if(!Enable_bar) Q<=#15 D;
endmodule

// Candidate dual octal 5 V registers, independent OE# per half.
// Power-up values are test seeds, not reset guarantees.
module wide374 #(parameter CQ=9)(
    input wire ca,cb,oa_n,ob_n,input wire [7:0] da,db,output wire [7:0] qa,qb);
    reg [7:0] a=8'h00,b=8'hff;
    // Ignore X -> initial pin levels at t=3 ns when seeding the package.
    always @(posedge ca) if($time>4) a<=#(CQ) da;
    always @(posedge cb) if($time>4) b<=#(CQ) db;
    assign #(3,3,3) qa=oa_n?8'hzz:a;
    assign #(3,3,3) qb=ob_n?8'hzz:b;
endmodule

module sst_read #(parameter FILE="", AA=70)(input wire [18:0] addr,output wire [7:0] q);
    reg [7:0] rom[0:524287];
    integer fd,n;
    reg ready=0;
    initial begin
        fd=$fopen(FILE,"rb");
        if(!fd) $fatal(1,"no image %s",FILE);
        n=$fread(rom,fd);
        $fclose(fd);
        if(n!=524288) $fatal(1,"bad image %s",FILE);
        ready=1;
    end
    wire [18:0] settled;
    assign #(AA) settled=addr;
    reg [7:0] data;
    always @(settled or ready) data=rom[settled];
    // Mark address transitions invalid. Not a worst-case hazard model.
    assign q=(addr===settled)?data:8'hxx;
endmodule

module packed_ram #(parameter ACCESS=70)(
    input wire [3:0] slot,input wire oe_n,we_n,inout wire [7:0] dq);
    reg [7:0] mem[0:15]; // A14..4=0, CE#=0
    integer i;
    initial for(i=0;i<16;i=i+1) mem[i]=(i*43+19)&255;
    wire [3:0] stable;
    assign #(ACCESS) stable=slot;
    wire read_ok;
    assign #(35,3) read_ok=oe_n==0 && we_n==1;
    assign dq=read_ok ? ((slot===stable)?mem[slot]:8'hxx) : 8'hzz;
    always @(posedge we_n) if($time>4 && oe_n) mem[slot]<=dq;
endmodule
