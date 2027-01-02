# SPDX-License-Identifier: MIT
"""Compare bus ACK, map progress, pad, read and direction signals on every cycle."""
from play_fps1470 import OUT
from loader_cart1102 import run


def test(k):
    def source(d,n):
        text=(d/'nes_sink_bus165.sv').read_text()
        assert 'initial $readmemh("sink-program.hex",program_rom);' in text
        return text.replace('module nes_sink_bus165(',f'module ref{n}(').replace(
            'initial $readmemh("sink-program.hex",program_rom);',
            'initial for(integer i=0;i<$size(program_rom);i++)program_rom[i]=i;')
    tb=source(OUT/k/'fit/inputs',0)+source(OUT/('fit-select2' if k=='vrc6' else 'fit-'+k)/'inputs',1)+"""
module bus1470;
 bit clk,reset,active,stop,fault,rd,wr,sel,ready;
 bit [7:0] menu,data,pkt;
 bit [23:0] address;
 bit [8:0] length;
 bit [31:0] sampled;
 wire [59:0] a[0:1];
 @DUT@
 integer count=0,progress=0,ack=0,pads=0;
 task tick;
   #3;clk=1;#3;clk=0;#2;
   if(a[0]!==a[1])$fatal(1,"bus mismatch at %d %h %h",count,a[0],a[1]);
   count++;
   if(a[0][31])progress++;
   if(a[0][30])ack++;
   if(a[0][16])pads++;
 endtask
 initial begin
   reset=1;rd=1;wr=1;tick();tick();reset=0;active=1;
   for(int j=0;j<256;j++)begin
     {stop,fault,active}=j[7:5];address=24'h006000+j[4:0];sampled={address,8'ha5};
     wr=0;repeat(5)tick();wr=1;repeat(5)tick();
   end
   for(int i=0;i<150000;i++)begin
     reset=($urandom_range(80)==0);
     {rd,wr,sel,ready,active,stop,fault}=$urandom;
     menu=$urandom;data=$urandom;pkt=$urandom;length=$urandom;
     case($urandom_range(4))
       0:address=24'h006000+$urandom_range(31);
       1:address=24'h400000+$urandom_range(1);
       2:address=24'h00601d;
       default:address=$urandom;
     endcase
     sampled={address,(i[1] ? data : 8'ha5)};tick();
   end
   if(!progress || !ack || !pads)$fatal(1,"no coverage");
   $display("PASS bus %d cycles %d progress %d ack %d pad",count,progress,ack,pads);
   $finish;
 end
endmodule
"""
    # 2+8+8+2+8+1+1+4+8+1+1+16=60
    tb=tb.replace('@DUT@','\n'.join(f"""
    ref{i} unit{i}(menu,sampled,a[{i}][59],a[{i}][58],a[{i}][57:50],
      clk,reset,active,stop,fault,address,rd,wr,sel,data,
      a[{i}][49:42],a[{i}][41],a[{i}][40],ready,length,pkt,a[{i}][39:32],
      a[{i}][31],a[{i}][30],a[{i}][29:26],a[{i}][25:18],a[{i}][17],a[{i}][16],a[{i}][15:0]);
    """ for i in range(2)))
    result=run('bus-'+k,OUT,'bus1470',tb,'',OUT=OUT)
    print(k,next(l for l in result.splitlines() if 'PASS bus' in l),flush=True)
