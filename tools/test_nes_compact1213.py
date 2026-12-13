# SPDX-License-Identifier: MIT
"""Compare the compact FIFO against the 1212 exporter and SPI wire format."""
import sys
from pathlib import Path
from build_nes_window1207 import P,replace
from test_nes_sram1211 import simulate

OLD=P/"nes-window1212/fit02/inputs"


def paired(wd,sources):
    ref="nes_native_export203"
    (wd/"old_export.sv").write_text((OLD/(ref+".sv")).read_text().replace(
        "module "+ref,"module export1212_reference"))
    sources.append("old_export.sv")
    drv=wd/"driver.sv"
    s=drv.read_text()
    instance=s[s.index(" nes_native_export203 #"):]
    instance=instance[:instance.index(".detached());")+len(".detached());")]
    old=instance.replace(ref,"export1212_reference").replace(" exporter("," golden(")
    for pin in ("release_frame","query","query_kind","query_index","query_generation","error"):
        old=old.replace("."+pin+"("+old.split("."+pin+"(")[1].split(")")[0]+")","."+pin+"()")
    old=old.replace(".tx_data(src_data)",".tx_data(gold)").replace(".tx_valid(src_valid)",".tx_valid(gold_valid)")
    replace(drv,[(instance,instance+"\n"+old),('   $display("PASS1211 SRAM',
        '   $display("PASS1213 exporter %0d map %0d other",maps1213,pushed-maps1213);\n   $display("PASS1211 SRAM')])
    replace(wd/"sram1211_input.svh",[
        (" reg dst_clk=0;",""" wire [95:0] gold;
 wire gold_valid;
 integer maps1213=0;
 reg dst_clk=0;"""),
        ("   if(src_valid && src_ready)begin\n     expected1211[pushed%4096]=src_data;",
         """   if(src_valid!==gold_valid)$fatal(1,"export cadence");
   if(src_valid && src_ready)begin
     if(gold[95:93]==0)begin
       if(src_data[95:72]!=={7'b0,gold[63],gold[15:0]})$fatal(1,"compact source");
       maps1213++;
     end else if(gold!==src_data)$fatal(1,"ordinary source");
     expected1211[pushed%4096]=gold;"""),
        (" always @(posedge dst_clk)if(host_valid)begin",""" reg [15:0] test_gen;
 reg [12:0] test_pos;
 wire [95:0] expanded1213=host_data[95:93]==0 ?
   {3'd0,test_gen,test_pos,host_data[16],47'd0,host_data[15:0]} : host_data;
 always @(posedge dst_clk)if(host_valid)begin
   if(host_data[95:93]==7 && host_data[76:64]==0)begin
     test_gen<=host_data[92:77];test_pos<=0;
   end
   if(host_data[95:93]==0)test_pos<=test_pos+1'b1;"""),
        ("expected1211[popped%4096]!==host_data","expected1211[popped%4096]!==expanded1213")
    ])


if __name__=="__main__":
    out,questa,board=map(Path,sys.argv[1:])
    simulate(out,questa,board,False,paired)
