// End-to-end trace from the actual Python port driver. No internal test write.
`timescale 1ns/1ps
module read_tb #(parameter HALF=125.0, AA=70);
    reg clk=0,rst_n=0,cs=1,wr=1,a0=0,rd=1;
    reg [7:0] c=0,mask=255;
    tri0 [7:0] bus;
    wire [7:0] rb;
    assign bus=rb;
    assign bus=mask[0]?c:8'bz;
    wire [7:0] dac;
    wsg10 #(AA,AA) x(clk,rst_n,cs,wr,a0,bus[4:0],dac,rd,rb);
    initial begin #200; forever #(HALF) clk=~clk; end
    integer f,o,r,lo,hi,m,j,wait_ns,rows=0,reads=0,snaps=0,writes=0,frames=0;
    reg [7:0] expect_byte;
    always @(posedge x.cmd[6]) if(x.cmd[5]) begin
        if(x.oe_n || !x.drive_n || x.dq!==x.U5.mem[x.slot] || ^x.dq===1'bx)
            $fatal(1,"invalid SRAM capture");
        expect_byte=x.dq;
        snaps=snaps+1;
    end
    always @(posedge x.we_n) if($time>20) begin
        writes=writes+1;
        if(x.slot==15) frames=frames+1;
    end
    always @(negedge clk) begin
        if(!x.oe_n && !x.drive_n) $fatal(1,"SRAM bus contention");
        if(!rd && mask) $fatal(1,"C bus contention");
    end
    integer old_writes,old_snaps;
    initial begin
        f=$fopen("build/read_stim.txt","r");
        o=$fopen("build/read_out.txt","w");
        if(!f || !o) $fatal(1,"file");
        #2400;
        if(x.state!==255 || x.cmd!==0) $fatal(1,"reset failed");
        rst_n=1;
        #31000;
        rst_n=0;
        #2500;
        if(x.state!==255 || x.cmd!==0) $fatal(1,"repeat reset failed");
        // Former single-step opcode must have no effect under reset.
        old_writes=writes;cs=0;wr=1;c=17;#30000;
        if(x.state!==255 || writes!=old_writes || x.we_n!==1) $fatal(1,"reset escaped");
        cs=1;wr=1;c=0;#2000;
        while(!$feof(f)) begin
            r=$fscanf(f,"%h %h %h %d",lo,hi,m,wait_ns);
            if(r==4) begin
                rows=rows+1;
                // FT232H writes D before C. Require release on both turnarounds.
                old_writes=writes;old_snaps=snaps;
                if(!lo[3] && (mask||m)) $fatal(1,"read before release");
                if(m && !rd) $fatal(1,"output before release");
                {cs,rst_n,wr,a0,rd}=lo[7:3];
                #80;
                c=hi; mask=m;
                #(wait_ns);
                if(!rd) begin
                    if(^bus===1'bx || bus!==expect_byte) $fatal(1,"bad read %h %h",bus,expect_byte);
                    reads=reads+1;
                    $fdisplay(o,"%02x",bus);
                end else if(rb!==8'hzz) $fatal(1,"no release");
            end
        end
        if(snaps!=48 || reads!=3*snaps) $fatal(1,"coverage snaps %d reads %d",snaps,reads);
        $display("PASS readback captures=%0d bus_samples=%0d vectors=%0d",snaps,reads,rows);
        $finish;
    end
endmodule
