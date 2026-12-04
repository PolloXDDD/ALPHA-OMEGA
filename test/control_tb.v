`timescale 1ns/1ps
module tb;
    reg clk=0, rst_n=0, shift_en=0, shift_data=0, latch=0;
    wire [599:0] ins, outs;
    wire [7:0] code;
    wire valid;
    alpha_omega_control dut(clk,rst_n,shift_en,shift_data,latch,ins,outs,code,valid);
    always #5 clk=~clk;
    task frame(input [9:0] a,b,input [7:0] d);
        reg [27:0] bits;
        integer j;
        begin
            bits={a,b,d};
            for(j=27;j>=0;j=j-1) begin
                @(negedge clk); shift_en=1; shift_data=bits[j];
            end
            @(negedge clk); shift_en=0; latch=1;
            @(negedge clk); latch=0;
        end
    endtask
    integer i;
    initial begin
        repeat(2) @(negedge clk);
        rst_n=1;
        for(i=0;i<600;i=i+1) begin
            frame(i,599-i,i%256);
            if(!valid || ins !== (600'b1 << i) || outs !== (600'b1 << (599-i)) || code !== (i%256))
                $fatal(1,"Address mismatch %0d",i);
        end
        frame(600,0,0);
        if(valid || ins!=0 || outs!=0) $fatal(1,"Invalid right address accepted");
        frame(0,1023,0);
        if(valid || ins!=0 || outs!=0) $fatal(1,"Invalid left address accepted");
        @(negedge clk); latch=1;
        @(negedge clk); latch=0;
        if(valid) $fatal(1,"Incomplete frame accepted");
        $display("PASS: 600 addresses per edge, bounds and incomplete frame");
        $finish;
    end
endmodule
