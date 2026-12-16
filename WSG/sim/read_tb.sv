// End-to-end trace from the actual Python port driver. No internal test write.
`timescale 1ns/1ps
module read_tb #(parameter HALF=125.0, AA=70);
    reg clk=0,run=0,cs=1,wr=1,a0=0,rd=1;
    reg [7:0] c=0,mask=31;
    tri0 [7:0] bus;
    wire [7:0] rb;
    assign bus=rb;
    assign bus[4:0]=mask[0]?c[4:0]:5'bz;
    wire [3:0] w,v;
    wsg10 #(AA,AA) x(clk,run,cs,wr,a0,bus[4:0],w,v,rd,rb);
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
        while(!$feof(f)) begin
            r=$fscanf(f,"%h %h %h %d",lo,hi,m,wait_ns);
            if(r==4) begin
                rows=rows+1;
                // FT232H writes D before C. Require release on both turnarounds.
                old_writes=writes;old_snaps=snaps;
                if(!lo[3] && (mask||m)) $fatal(1,"read before release");
                if(m && !rd) $fatal(1,"output before release");
                {cs,run,wr,a0,rd}=lo[7:3];
                #80;
                c=hi; mask=m;
                #(wait_ns);
                if(!run && lo[7:4]==0 && hi==17) begin
                    if(writes-old_writes!=16 || x.state!=255) $fatal(1,"bad step");
                end else if(!run && lo[7:4]==0 && hi==16) begin
                    if(writes!=old_writes || x.state!=255 || snaps!=old_snaps+1)
                        $fatal(1,"read modified RAM");
                end
                if(!rd) begin
                    if(^bus===1'bx || bus!==expect_byte) $fatal(1,"bad read %h %h",bus,expect_byte);
                    reads=reads+1;
                    $fdisplay(o,"%02x",bus);
                end else if(rb!==8'hzz) $fatal(1,"no release");
            end
        end
        if(snaps!=112 || reads!=3*snaps) $fatal(1,"coverage snaps %d reads %d",snaps,reads);
        $display("PASS readback captures=%0d bus_samples=%0d vectors=%0d",snaps,reads,rows);
        $finish;
    end
endmodule
