// FT232H/PSG3-style write port. No MCU / PC / audio device access.
// C[4:0] on the address beat, C[3:0] on the data beat. Active-low CS, WR, reset.
// WR must be low while changing A0 or CS. Start each transaction with an address.
// One outstanding word, no ACK: space data strobes >= 4 uninterrupted core clocks.
// Only sample write_addr/data on rising core_clk with write_en high.
`timescale 1ns/1ps
module wsg_async_bus(
    input wire core_clk, rst_n, cs_n, wr_n, a0,
    input wire [7:0] bus_d,
    output wire write_en,
    output wire [4:0] write_addr,
    output wire [3:0] write_data
);
    wire cs, address_mode, selected, addr_edge, armed, enabled, commit;
    wire [7:0] addr_latched;
    wire toggle, toggle_n, sync1, sync2, seen;

    hc04 u1(.A1(cs_n), .Y1(cs), .A2(a0), .Y2(address_mode),
            .A3(1'b0), .Y3(), .A4(1'b0), .Y4(),
            .A5(1'b0), .Y5(), .A6(1'b0), .Y6());
    hc08 u2(.A1(cs), .B1(rst_n), .Y1(selected),
            .A2(address_mode), .B2(wr_n), .Y2(addr_edge),
            .A3(armed), .B3(a0), .Y3(enabled),
            .A4(enabled), .B4(wr_n), .Y4(commit));

    // The scratch latch may change while deselected. U4A then stays cleared,
    // so neither a stale address nor a data-only transfer can issue a request.
    hc374 u3(.OE_n(1'b0), .CP(addr_edge), .D(bus_d), .Q(addr_latched));
    hc74 u4(.CLR1(selected), .PRE1(1'b1), .CLK1(addr_edge),
            .D1(1'b1), .Q1(armed), .Q1_n(),
            .CLR2(rst_n), .PRE2(1'b1), .CLK2(commit),
            .D2(toggle_n), .Q2(toggle), .Q2_n(toggle_n));

    // U5 and U6A hold all nine payload bits. A new address beat cannot
    // modify a command already crossing into the audio domain.
    hc374 u5(.OE_n(1'b0), .CP(commit), .D({addr_latched[3:0],bus_d[3:0]}),
             .Q({write_addr[3:0],write_data}));
    hc74 u6(.CLR1(rst_n), .PRE1(1'b1), .CLK1(commit),
            .D1(addr_latched[4]), .Q1(write_addr[4]), .Q1_n(),
            .CLR2(rst_n), .PRE2(1'b1), .CLK2(core_clk),
            .D2(sync2), .Q2(seen), .Q2_n());
    hc74 u7(.CLR1(rst_n), .PRE1(1'b1), .CLK1(core_clk),
            .D1(toggle), .Q1(sync1), .Q1_n(),
            .CLR2(rst_n), .PRE2(1'b1), .CLK2(core_clk),
            .D2(sync1), .Q2(sync2), .Q2_n());
    // Synchronous enable only. Never connect this pulse to a clock or /WE.
    hc86 u8(.A1(sync2), .B1(seen), .Y1(write_en),
            .A2(1'b0), .B2(1'b0), .Y2(), .A3(1'b0), .B3(1'b0), .Y3(),
            .A4(1'b0), .B4(1'b0), .Y4());
endmodule
