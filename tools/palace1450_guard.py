# SPDX-License-Identifier: MIT
"""Clean, interrupted and partially-changed mask writes on the candidate."""
from guard_fps1440 import TB,run
from palace1450 import ROOT
from test_boards1338 import change

def check():
    tb=change(TB,'wire stable,invalid,blank,we_n;',"""wire stable,invalid,we_n;
 wire [8:0] indexed;
 wire blank=(indexed==9'h100);""")
    tb=change(tb,'.blank_bg(blank)','.blank_bg(indexed)')
    tb=change(tb,'bit clear,valid,allow;','bit clear,valid,allow; bit [7:0] line_mask;')
    tb=change(tb,'.blank(allow)','.blank({allow,line_mask})')
    tb=change(tb,'$display("PASS dirty restore lanes and BG exclusions");',"""
  for(int j=0;j<8;j++)write_byte(j[0],j,8'h6a);
  refresh();addr=7;tick();
  if(indexed!==9'h16a)$fatal(1,"stripe mask");
  for(int lane=0;lane<16;lane++)begin
   write_byte(lane[0],lane,(lane<8 ? 8'h6a : 0)^1);
   if(indexed!==9'h16a)$fatal(1,"changed while held");
   refresh();addr=0;tick();
   if(indexed[8])$fatal(1,"missed change at byte %d",lane);
   write_byte(!lane[0],lane,lane<8 ? 8'h6a : 0);
   refresh();addr=0;tick();
   if(indexed!==9'h16a)$fatal(1,"restore stripe");
  end
  clear=1;tick();clear=0;valid=1;allow=1;
  for(int j=1;j<=255;j++)begin
    clear=1;tick();clear=0;
    line_mask=j;ev=64'h8000000000000abc;tick();
    ev=64'h000002130080e002;#1;
    if(folded!==64'h800002130080eabc)$fatal(1,"line alias");
    line_mask=j^1;#1;if(folded!==ev)$fatal(1,"mask mismatch");
    line_mask=j;allow=0;#1;if(folded!==ev)$fatal(1,"invalid line");allow=1;
    for(int i=0;i<3;i++)begin
     ev=64'd2 | (64'd1<<(i==0?49:i==1?56:61));#1;if(folded!==ev)$fatal(1,"obj or split");
    end
    ev=2;line_mask=0;tick();ev=3;#1;
    if(folded!==64'd2)$fatal(1,"lost blank");
    line_mask=j;#1;if(folded!==64'h8000000000000abc)$fatal(1,"lost line");
    clear=1;tick();clear=0;#1;if(folded!==ev)$fatal(1,"stale line");
  end
  $display("PASS dirty restore all 16 byte lanes, 255 masks and BG exclusions");""")
    print(next(s for s in run('guard',ROOT/'fixed/cool','checks',tb,'nes_checkpoint_memory',OUT=ROOT/'fixed').splitlines() if '# PASS ' in s))

if __name__=='__main__':check()
