// Functional net model from wsg.png. Active-low PROM windows are idealized.
// This is NOT a component count or a model of analog settle times.
`timescale 1ns/1ps
module namco_wsg(
    input wire [5:0] h,
    input wire ce6_n, wr0_n, wr1_n, sound_on,
    input wire [3:0] ab, db,
    output wire [3:0] ctrl,
    output reg [3:0] wave_out, vol_out
);
    reg [3:0] prom3m[0:255], prom1m[0:255];
    initial begin
        $readmemh("build/3m.hex",prom3m);
        $readmemh("build/1m.hex",prom1m);
    end
    // 3M A7 link grounded, A6=/WR0. RM5 pulls disabled outputs high.
    wire [7:0] a3m={1'b0,wr0_n,h};
    assign ctrl=ce6_n ? 4'hf : prom3m[a3m];

    // 3L 157, 3K 158. Bits on the internal SRAM cells are inverted.
    // No assumed power-on contents. The test host initializes both banks.
    reg [3:0] mem2k[0:15], mem2l[0:15];
    reg [3:0] sum_q;
    reg carry_q, previous_msb;
    wire [3:0] addr=h[1] ? h[5:2] : ab;
    wire [3:0] din=~(h[1] ? sum_q : db);
    wire [3:0] qk=~mem2k[addr], ql=~mem2l[addr];
    // Assume stable data and address over the active write window.
    always @(negedge ctrl[1]) mem2k[addr] <= din;
    always @(negedge wr1_n)   mem2l[addr] <= din;

    // 1K -> 1L. 1L.6D takes the PREVIOUS sum bit 3, not the carry.
    wire [4:0] add={1'b0,qk}+{1'b0,ql}+carry_q;
    always @(posedge ctrl[0] or negedge ctrl[3]) begin
        if (!ctrl[3]) {carry_q,sum_q,previous_msb} <= 6'd0;
        else {carry_q,sum_q,previous_msb} <= {add,sum_q[3]};
    end

    // 1M address and 2M latch. Stop at the two digital nibbles before 1N.
    wire [7:0] a1m={qk[2:0],sum_q,previous_msb};
    always @(posedge ctrl[2] or negedge sound_on) begin
        if (!sound_on) {wave_out,vol_out} <= 8'h00;
        else {wave_out,vol_out} <= {prom1m[a1m],ql};
    end
endmodule
