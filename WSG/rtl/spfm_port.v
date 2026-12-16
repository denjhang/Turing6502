// SPFM slot, YM2413-style ADDRESS then DATA. No FIFO or busy output.
// Hold CS and A0 stable throughout /WR low and across its rising edge.
// Always send an address after reset. Space data writes by >= 4 periods of 2H.
// Ideal logic only. Verify delay, TTL levels, hazards and setup/hold on hardware.
`timescale 1ns/1ps
module spfm_port(
    input wire clk6, rst_n, cs_n, wr_n, a0,
    input wire [7:0] bus_d,
    output wire [5:0] h,
    output wire [3:0] ab, db,
    output wire wr0_n, wr1_n, select_2h
);
    wire cascade;
    hc161 lo(.CP(clk6),.MR(rst_n),.CEP(1'b1),.CET(1'b1),.PE(1'b1),
             .D0(1'b0),.D1(1'b0),.D2(1'b0),.D3(1'b0),
             .Q0(h[0]),.Q1(h[1]),.Q2(h[2]),.Q3(h[3]),.TC(cascade));
    hc161 hi(.CP(clk6),.MR(rst_n),.CEP(1'b1),.CET(cascade),.PE(1'b1),
             .D0(1'b0),.D1(1'b0),.D2(1'b0),.D3(1'b0),
             .Q0(h[4]),.Q1(h[5]),.Q2(),.Q3(),.TC());

    wire [3:0] strobes_n, slots_n;
    wire raw1_n, bank, toggle, toggle_n, s1, s2, s3, request;
    wire [7:0] addr;
    // Half B limits the 2L write to the active-low half cycle of /6M.
    spfm139 decoder(.ga_n(wr_n),.a({cs_n,a0}),.ya_n(strobes_n),
                    .gb_n(raw1_n),.b({1'b0,clk6}),.yb_n(slots_n));
    assign wr1_n=slots_n[0];
    hc374 index_reg(.OE_n(1'b0),.CP(strobes_n[0]),.D(bus_d),.Q(addr));
    hc374 payload(.OE_n(1'b0),.CP(strobes_n[1]),
                  .D({addr[3:0],bus_d[3:0]}),.Q({ab,db}));
    hc74 control(.CLR1(rst_n),.PRE1(1'b1),.CLK1(strobes_n[1]),
                 .D1(addr[4]),.Q1(bank),.Q1_n(),
                 .CLR2(rst_n),.PRE2(1'b1),.CLK2(strobes_n[1]),
                 .D2(toggle_n),.Q2(toggle),.Q2_n(toggle_n));
    // Start request at H mod 4 = 2. Service once at H mod 4 = 1.
    hc174 sync(.CLK(h[1]),.CLR(rst_n),.D1(toggle),.D2(s1),.D3(s2),
               .D4(1'b0),.D5(1'b0),.D6(1'b0),
               .Q1(s1),.Q2(s2),.Q3(s3),.Q4(),.Q5(),.Q6());
    // 4F is counted in the sound core. One spare gate detects a new command.
    hc86 shared4f(.A1(h[1]),.B1(1'b0),.Y1(select_2h),
                  .A2(s2),.B2(s3),.Y2(request),
                  .A3(1'b0),.B3(1'b0),.Y3(),.A4(1'b0),.B4(1'b0),.Y4());
    hc138 window(.EA_n(h[1]),.EB_n(1'b0),.E3(request),
                 .A0(bank),.A1(h[0]),.A2(1'b0),
                 .Y0_n(),.Y1_n(),.Y2_n(wr0_n),.Y3_n(raw1_n),
                 .Y4_n(),.Y5_n(),.Y6_n(),.Y7_n());
endmodule

module spfm139(input wire ga_n,gb_n,input wire [1:0] a,b,
               output wire [3:0] ya_n,yb_n);
    assign ya_n=ga_n ? 4'hf : ~(4'b0001 << a);
    assign yb_n=gb_n ? 4'hf : ~(4'b0001 << b);
endmodule
