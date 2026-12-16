// Compare both ports against a local RPFM-style bus waveform, not a device trace.
`timescale 1ns/1ps
module spfm_tb;
    reg clk=0, rst_n=1, cs_n=1, wr_n=1, a0=0;
    reg [7:0] d=8'hff;
    always #81.38 clk=~clk;
    wire [5:0] h;
    wire [3:0] ab, db, ctrl;
    wire wr0_n, wr1_n, select_2h, old_en;
    spfm_port dut(clk,rst_n,cs_n,wr_n,a0,d,h,ab,db,wr0_n,wr1_n,select_2h);
    namco_wsg sound({h[5:2],select_2h,h[0]},clk,wr0_n,wr1_n,rst_n,
                    ab,db,ctrl,,);
    wsg_async_bus old(clk,rst_n,cs_n,wr_n,a0,d,old_en,,);
    integer legacy=0, writes=0, sent=0, w0=0, w1=0, i;
    reg [8:0] expected;
    always @(posedge clk) if(rst_n && old_en) legacy=legacy+1;
    task automatic observe(input bit bank);
        begin
            if(h[1:0]!==1 || clk!==0 || {bank,ab,db}!==expected || writes>=sent)
                $fatal(1,"Unexpected RAM write at %t H=%d bank=%d AB=%h DB=%h sent=%d writes=%d",$time,h,bank,ab,db,sent,writes);
            writes=writes+1;
            #1;
            if((bank ? sound.mem2l[ab] : sound.mem2k[ab]) !== (~db))
                $fatal(1,"RAM contents disagree");
        end
    endtask
    // Ignore the original 3M automatic phase feedback slots.
    always @(negedge ctrl[1]) if(rst_n && !select_2h) begin
        w0=w0+1;
        observe(0);
    end
    always @(negedge wr1_n) if(rst_n) begin
        w1=w1+1;
        observe(1);
    end

    task automatic tx(input [4:0] addr,input [3:0] data,input bit split,
                      input integer step_ns,input bit ignore_slot);
        begin
            cs_n=ignore_slot; d={3'd0,addr}; a0=0;
            #(step_ns) wr_n=0;
            #(step_ns) wr_n=1;
            #(step_ns/2) if(split) cs_n=1;
            #(step_ns-step_ns/2) d={4'd0,data}; a0=1;
            #(step_ns/2) cs_n=ignore_slot;
            #(step_ns-step_ns/2) wr_n=0;
            #(step_ns)
            if(!ignore_slot) begin
                expected={addr,data};
                sent=sent+1;
            end
            wr_n=1;
            #(step_ns) d=8'hff; a0=0;
            cs_n=1;
        end
    endtask
    initial begin
        if($test$plusargs("vcd")) begin
            $dumpfile("build/spfm.vcd");
            $dumpvars(0,spfm_tb);
        end
        #5 rst_n=0; #2000 rst_n=1; #201;
        tx(5'h05,4'h3,0,20000,0);
        tx(5'h15,4'hc,0,20000,0);
        $display("RPFM-style 20us steps: commands=%0d old_port_events=%0d new_RAM_writes=%0d",sent,legacy,writes);
        if(writes!=2 || sound.mem2k[5]!==4'hc || sound.mem2l[5]!==4'h3)
            $fatal(1,"wave/volume example failed");
        legacy=0;
        tx(5'h0a,4'h1,1,20000,0);
        tx(5'h1a,4'h7,1,20000,0);
        $display("Split CS: commands=2 old_port_events=%0d new_RAM_writes=%0d",legacy,writes-2);
        if(writes!=4) $fatal(1,"split failed");
        tx(5'h05,4'h0,0,20000,1);
        if(writes!=4) $fatal(1,"unselected slot wrote");
        for(i=0;i<512;i=i+1) begin
            #1007;
            tx(i[4:0],i[8:5],i[0],500,0);
        end
        #5000;
        if(sent!=516 || writes!=sent || w0!=258 || w1!=258)
            $fatal(1,"lost or extra write");
        $display("SPFM OK commands=%0d writes=%0d bank0=%0d bank1=%0d",sent,writes,w0,w1);
        $finish;
    end
endmodule
