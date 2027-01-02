# SPDX-License-Identifier: MIT
"""EX5. Keep the loader serial saturating and its registered Gray publication intact."""
from play_fps1470 import OUT
from shutil import copytree


def prepare():
    dst=OUT/'epoch/ex5'
    copytree(OUT/'ex5/fit/inputs',dst)
    f=dst/'nes_source_epoch207.sv'
    src=f.read_text()
    i=src.index(' wire [31:0] next_serial')
    j=src.index(' // Gray publication',i)
    assert "if(serial==32'hffffffff)exhausted<=1;" in src[i:j]
    f.write_text(src[:i]+""" // Track each half's all-ones state on the same increment.
 reg low_full1470,high_full1470;
 always @(posedge mem_clk or posedge reset)begin
  if(reset)begin serial<=0;exhausted<=0;low_full1470<=0;high_full1470<=0;end
  else if(load_begin)begin
   if(low_full1470 && high_full1470)exhausted<=1;
   else begin
    serial[15:0]<=serial[15:0]+16'd1;
    low_full1470<=serial[15:0]==16'hfffe;
    if(low_full1470)begin
     serial[31:16]<=serial[31:16]+16'd1;
     high_full1470<=serial[31:16]==16'hfffe;
    end
   end
  end
 end
"""+src[j:],newline='\n')


if __name__=='__main__':prepare()
