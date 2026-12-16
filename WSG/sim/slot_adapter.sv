// Experimental host-side queue. A logical offset is {bank,AB[3:0]}.
// Bank 0 selects /WR0 via 3M.A6, bank 1 writes 2L through /WR1.
// Scheduling is external to the 1980 sound block. No CPU pause or clock gate.
`timescale 1ns/1ps
module slot_adapter(
    input wire clk, rst_n, we,
    input wire [4:0] wa,
    input wire [3:0] wd,
    output reg [5:0] h,
    output wire ce6_n, wr0_n, wr1_n,
    output wire [3:0] ab, db
);
    reg pending;
    reg [8:0] word_q;
    wire service=pending && h[1:0]==2'b01;
    assign {ab,db}=word_q[7:0];
    assign ce6_n=clk || !rst_n;
    assign wr0_n=!(service && !word_q[8]);
    assign wr1_n=!(service && word_q[8] && !ce6_n);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pending<=0; h<=0; word_q<=0;
        end else begin
            h<=h+1'b1;
            if (we) begin
                if (pending && !service) $fatal(1,"host queue overflow");
                word_q<={wa,wd}; pending<=1;
            end else if (service) pending<=0;
        end
    end
endmodule
