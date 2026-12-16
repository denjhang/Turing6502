`timescale 1ns/1ps
module tb;
    reg clk=0, rst_n=1, cs_n=1, wr_n=1, a0=0;
    reg [7:0] bus_d=0;
    always #81.380 clk=~clk; // approximately 6.144 MHz
    wire we;
    wire [4:0] wa;
    wire [3:0] wd;
    wire [5:0] h;
    wire [3:0] ctrl,ab,db,wave_out,vol_out;
    wire ce6_n,wr0_n,wr1_n;
    reg sound_on=0, trace_run=0;
    wsg_async_bus dut(clk,rst_n,cs_n,wr_n,a0,bus_d,we,wa,wd);
    slot_adapter sched(clk,rst_n,we,wa,wd,h,ce6_n,wr0_n,wr1_n,ab,db);
    namco_wsg chip(h,ce6_n,wr0_n,wr1_n,sound_on,ab,db,ctrl,wave_out,vol_out);

    integer fd, sent=0, received=0, cycles=0, frames=0;
    reg [8:0] expected[0:2047];
    integer serviced=0;
    reg [31:0] coverage=0;
    integer i,j;
    always @(posedge clk) begin
        if (!rst_n) cycles=0;
        else begin
            cycles=cycles+1;
            if (we!==0 && we!==1) $fatal(1,"unknown write enable");
            if (we) begin
                if (received>=sent) $fatal(1,"unrequested write at %t",$time);
                if ({wa,wd}!==expected[received])
                    $fatal(1,"write %0d expected %h got %h",received,expected[received],{wa,wd});
                received=received+1;
                coverage[wa]=1;
                $fdisplay(fd,"W %0d %0d %0d",cycles,wa,wd);
            end
        end
    end
    always @(negedge clk) begin
        #20;
        if (rst_n) begin
            if (!wr0_n || !wr1_n) begin
                if (h[1:0]!=1 || !wr0_n && !wr1_n || serviced>=received)
                    $fatal(1,"bad service window");
                if ({wr0_n,ab,db}!==expected[serviced])
                    $fatal(1,"wrong host payload at service");
                if (ctrl[1]!==wr0_n) $fatal(1,"3M did not select 2K correctly");
                serviced=serviced+1;
                $fdisplay(fd,"B %0d %0d %0d %0d",h,wr0_n,ab,db);
            end
            if (trace_run) begin
                $fdisplay(fd,"T %0d %x %x %x %x %x %x %x",h,ctrl,
                    chip.sum_q,chip.carry_q,chip.previous_msb,chip.a1m,wave_out,vol_out);
                if (h==63) frames=frames+1;
            end
        end
    end

    task automatic flush;
        begin
            repeat(9) @(negedge clk);
            if (sent!=received || sent!=serviced) $fatal(1,"missing writes %0d/%0d/%0d",serviced,received,sent);
        end
    endtask
    task automatic restart;
        begin
            rst_n=0;
            #51; cs_n=1; wr_n=1; a0=0; bus_d=0;
            repeat(4) @(negedge clk);
            #19; rst_n=1;
            $fdisplay(fd,"R");
        end
    endtask
    task automatic address_beat(input [7:0] address);
        begin
            wr_n=0; #31; cs_n=0; #29; bus_d=address; #39;
            wr_n=1; #48; wr_n=0; #31;
        end
    endtask
    task automatic write_cmd(input [7:0] address,input [7:0] value);
        begin
            address_beat(address);
            bus_d=value; #25; a0=1; #44;
            expected[sent]={address[4:0],value[3:0]}; sent=sent+1;
            wr_n=1; #53; wr_n=0; #27;
            cs_n=1; #29; a0=0; #33; wr_n=1;
            // Next data edge >= 680 ns away. Next address can precede delivery.
            #291;
        end
    endtask
    task automatic data_only;
        begin
            wr_n=0; #40; cs_n=0; a0=1; bus_d=8'hff;
            #53;wr_n=1; #47;wr_n=0; #30;cs_n=1; #33;a0=0; #24;wr_n=1;
        end
    endtask
    initial begin
        fd=$fopen("build/events.txt","w");
        if (fd==0) $fatal(1,"trace not open");
        if ($test$plusargs("vcd")) begin
            $dumpfile("build/port.vcd");
            $dumpvars(1,tb);
            $dumpvars(0,tb.dut,tb.sched,tb.chip);
        end
        restart();
        // Unselected pulses, data without address, aborted address, reset.
        wr_n=0; #25; a0=1; #63; wr_n=1; #33; wr_n=0; #22;a0=0;
        data_only(); flush();
        address_beat(8'h1f); cs_n=1; #43; data_only(); flush();
        address_beat(8'h05); restart(); data_only(); flush();
        rst_n=0; #50;address_beat(8'h14); bus_d=8'hff; a0=1; #40; wr_n=1; #55;
        restart(); flush();
        // All 32 addresses and all 16 payloads. Unused upper bits toggle.
        for(i=0;i<16;i=i+1) for(j=0;j<32;j=j+1) begin
            #((i*7+j*19)%97);
            write_cmd((j*17)%32 | ((i%8)<<5),i | ((j%16)<<4));
        end
        flush();
        if (coverage!==32'hffffffff || received!=512) $fatal(1,"incomplete port sweep");
        // A new transaction with the same payload is still a new command.
        write_cmd(5,4); write_cmd(5,4); flush();
        restart();
        // No physical reset on 2K/2L. Clear all increments before clearing phases.
        for(i=16;i<32;i=i+1) write_cmd(i,0);
        for(i=0;i<16;i=i+1) write_cmd(i,0);
        flush();
        // Preload waveform and volume. Odd increments exercise nibble carries.
        write_cmd(5,0); write_cmd(10,3); write_cmd(15,7);
        write_cmd(21,12); write_cmd(26,9); write_cmd(31,7);
        flush();
        wait(h==0); #5; sound_on=1; trace_run=1;
        // Sweep during playback, not just while stopped.
        for(i=0;i<16;i=i+1) begin
            if (i!=5 && i!=10 && i!=15) write_cmd(16+i, (i*7+13)%16);
        end
        flush();
        wait(frames==4);
        if ($test$plusargs("vcd")) $dumpoff;
        for(i=0;i<8;i=i+1) begin
            write_cmd(5,i); write_cmd(10,7-i); write_cmd(15,i+8);
            repeat(64*72) @(posedge clk);
        end
        flush();
        wait(frames==584); @(posedge clk); #5;
        trace_run=0;
        $fdisplay(fd,"F %x %x",wave_out,vol_out);
        sound_on=0; #5;
        if ({wave_out,vol_out}!==8'b0) $fatal(1,"SOUND_ON did not clear 2M");
        if (received!=589 || serviced!=589 || frames!=584) $fatal(1,"incomplete test");
        $fclose(fd);
        $display("PORT OK writes=%0d serviced=%0d frames=%0d",received,serviced,frames);
        $finish;
    end
    initial #110000000 $fatal(1,"timeout");
endmodule
