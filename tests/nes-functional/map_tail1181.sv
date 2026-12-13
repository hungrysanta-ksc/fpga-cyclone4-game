// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module map_tail1181;
    reg clk=0, reset=1, stop=0, owned=1, start=0;
    always #5 clk=~clk;
    integer cycle=0, fd, g, expect_equal, a,b,i,begin_at,tests=0;
    reg [15:0] old[0:511],fresh[0:511];
    wire busy,done,equal;
    wire [8:0] index;
    // Consume RAM on the response cycle. Charge one address cycle and
    // deterministic competing port slots before accepting each response.
    wire sample=cycle%2==1 && cycle%7!=1;
    nes_map_tail1181 dut(clk,reset,stop,owned,start,sample,old[index],fresh[index],busy,done,equal,index);
    always @(posedge clk) cycle<=cycle+1;
    initial begin
        fd=$fopen("tails.txt","r");
        if(!fd)$fatal;
        repeat(3)@(negedge clk);
        reset=0;
        while($fscanf(fd,"%d %d",g,expect_equal)==2)begin
            for(i=0;i<512;i++)begin
                if($fscanf(fd,"%h %h",a,b)!=2)$fatal;
                old[i]=a;fresh[i]=b;
            end
            if(tests<2)begin
                start=1;@(negedge clk);start=0;
                wait(index==511);@(negedge clk);
                if(tests==0)stop=1;else owned=0;
                @(negedge clk);
                if(busy||done||equal)$fatal;
                stop=0;owned=1;
            end
            begin_at=cycle;start=1;@(negedge clk);start=0;
            while(!done)begin
                @(negedge clk);
                if(cycle-begin_at>1600)$fatal;
            end
            if(busy || equal!==expect_equal[0])$fatal;
            $display("TAIL %0d %0d %0d",g,cycle-begin_at,equal);
            tests++;
        end
        if(tests!=69)$fatal;
        $display("PASS tails=69 cancel=2");$finish;
    end
endmodule
