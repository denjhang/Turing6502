// Reference uses the two raw PROMs and separate K/L arrays, not the emitted LUTs.
`timescale 1ns/1ps
module wsg10_tb #(parameter AA=70, RAM_NS=70, BENCH=0);
    reg clk=0,rst_n=0,cs_n=1,wr_n=1,a0=0;
    reg [4:0] d=31;
    wire [7:0] dac;
    initial begin #200; forever #(BENCH ? 125.0 : 54.253) clk=~clk; end
    wsg10 #(AA,RAM_NS) x(clk,rst_n,cs_n,wr_n,a0,d,dac,1'b1,);
    reg [3:0] p1[0:255],p3[0:255],k[0:15],l[0:15];
    reg [4:0] sum=0;
    reg prev=0;
    reg [7:0] out_ref;
    reg [8:0] expect_cmd;
    reg [255:0] visited=0;
    integer i,started=0,captures=0,samples=0,issued=0,done=0;
    integer seqno=0,idx,addr;
    reg [1:0] applied;
    reg [3:0] payload;
    always @(negedge clk) begin applied=x.cmd[6:5]; payload=x.s2[3:0]; end
    reg [3:0] phases[0:5];
    realtime last_data,last_u6,last_u7,last_we,last_drive;
    always @(x.write_d) last_u6=$realtime;
    always @(x.result) last_u7=$realtime;
    always @(x.dq) last_data=$realtime;
    always @(negedge x.drive_n) last_drive=$realtime;
    always @(negedge x.we_n) last_we=$realtime;
    always @(posedge clk) if(started && (^x.cmd_d===1'bx || ^x.state_d===1'bx))
        $fatal(1,"unstable feedback %t",$time);
    always @(negedge clk) if(rst_n) begin
        if(!started && x.state==7*16) started=1;
        if(started) begin
            if(x.state!=={phases[seqno%6],4'b0000}+(seqno/6)%16)
                $fatal(1,"wrong state %h tick %d",x.state,seqno);
            seqno=seqno+1;
            if(!x.oe_n && !x.drive_n) $fatal(1,"bus conflict");
        end
    end
    always @(posedge x.oe_n) if(started) begin
        idx=captures%16;
        if(x.cmd_d[7] !== (idx!=5 && idx!=10 && idx!=15))
            $fatal(1,"DAC enable mismatch");
        if(x.slot!==idx[3:0] || x.dq!=={l[idx],k[idx]})
            $fatal(1,"read error s=%d got=%h expected=%h",idx,x.dq,{l[idx],k[idx]});
        if(^x.write_d===1'bx || ^x.result===1'bx ||
           $realtime-last_u6<6 || $realtime-last_u7<6)
            $fatal(1,"setup slot %d U6=%h U7=%h",idx,x.write_d,x.result);
        if(!p3[64+4*idx][3]) begin sum=0; prev=0; end
        if(!p3[66+4*idx][0]) begin
            prev=sum[3];
            sum={1'b0,k[idx]}+{1'b0,l[idx]}+sum[4];
        end
        if(!p3[67+4*idx][1]) k[idx]=sum[3:0];
        if(!p3[67+4*idx][2]) begin
            addr={k[idx][2:0],sum[3:0],prev};
            visited[addr]=1;
            out_ref=l[idx]*p1[addr];
            samples=samples+1;
        end
        // The command is applied after this slot's calculation.
        if(applied!==0) begin
            if(issued<=done || applied!==1+expect_cmd[8] ||
               idx!==expect_cmd[7:4] || payload!==expect_cmd[3:0])
                $fatal(1,"bad host op slot=%d cmd=%h want=%h",idx,x.cmd,expect_cmd);
            if(expect_cmd[8]) l[idx]=expect_cmd[3:0];
            else k[idx]=expect_cmd[3:0];
            done=done+1;
        end
        captures=captures+1;
        #25;
        if(samples>0 && dac!==out_ref)
            $fatal(1,"sample %d got=%h ref=%h",samples,dac,out_ref);
    end
    always @(posedge x.we_n) if(started) begin
        if($realtime-last_we<50 || $realtime-last_data<30 || x.drive_n!==0 ||
           x.dq!=={l[x.slot],k[x.slot]})
            $fatal(1,"write error at %t slot=%d DQ=%h",$time,x.slot,x.dq);
    end
    task automatic send(input [4:0] regno,input [3:0] data,input integer step_ns);
        begin
            wr_n=0; cs_n=0; a0=0; d={1'b0,regno[3:0]};
            #(step_ns) wr_n=1;
            #(step_ns) wr_n=0;
            #(step_ns) a0=1; d={regno[4],data};
            #(step_ns) expect_cmd={regno,data}; issued=issued+1; wr_n=1;
            #(step_ns) wr_n=0;
            #(step_ns) cs_n=1; a0=0; d=31; #100 wr_n=1;
            if(issued!=done) $fatal(1,"missed host write %d",issued);
        end
    endtask
    integer fd,j,rc,low,high,regno,nibble,start_cmd;
    initial begin
        $readmemh("build/1m.hex",p1);
        $readmemh("build/3m.hex",p3);
        phases[0]=7; phases[1]=6; phases[2]=14;
        phases[3]=8; phases[4]=12; phases[5]=15;
        for(i=0;i<16;i=i+1) {l[i],k[i]}=(i*43+19)&255;
        if($test$plusargs("vcd")) begin
            $dumpfile("build/wsg10.vcd");
            $dumpvars(1,wsg10_tb,x);
        end
        #1850 rst_n=1;
        #14901; // Ignore an unrelated slot. Always send an address after startup.
        a0=1; wr_n=0; #16000; wr_n=1; #773;
        #13000;
        if(!BENCH) begin
        for(i=0;i<32;i=i+1) send(i,0,20000);
        if($test$plusargs("vcd")) $dumpoff;
        for(i=0;i<512;i=i+1) send(i%32,i/32,12011);
        // Force the first voice to visit every phase of every waveform.
        for(i=16;i<=20;i=i+1) send(i,i==19 ? 8 : 0,12011);
        visited=0;
        for(i=0;i<8;i=i+1) begin
            send(5,i,12011);
            #355000;
        end
        #34000;
        if(done!=557 || samples<10000 || visited!=={256{1'b1}})
            $fatal(1,"coverage writes=%d samples=%d wave=%d",done,samples,$countones(visited));
        end
        if(BENCH) fd=$fopen("build/ft232h_4000000.txt","r");
        else fd=$fopen("build/ft232h.txt","r");
        for(j=0;j<570;j=j+1) begin
            rc=$fscanf(fd,"%h %h %h %h %d",low,high,regno,nibble,start_cmd);
            if(rc!=5) $fatal(1,"truncated FT trace");
            if(start_cmd) begin
                expect_cmd={regno[4:0],nibble[3:0]};
                issued=issued+1;
            end
            {cs_n,rst_n,wr_n,a0}=low[7:4];
            d=high[4:0];
            #(BENCH ? 40000 : 20000);
        end
        $fclose(fd);
        if(done!=(BENCH ? 57 : 614) || issued!=done || l[5] || l[10] || l[15])
            $fatal(1,"FT transaction or mute failed");
        if({l[4],l[3],l[2],l[1],l[0]} !== (BENCH ? 20'h02b41 : 20'h012c6))
            $fatal(1,"440 Hz increment mismatch");
        if(BENCH) $display("BENCH PASS 4MHz FT vectors=570 writes=57 increment=02B41 mute=OK");
        $display("FT232H replay PASS vectors=570 writes=57 including final mute");
        $display("PASS AA=%0d RAM=%0d writes=%0d slots=%0d samples=%0d wave_addr=%0d",
                 AA,RAM_NS,done,captures,samples,$countones(visited));
        $finish;
    end
endmodule
