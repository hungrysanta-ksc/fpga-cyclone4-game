# SPDX-License-Identifier: MIT
"""Read the full CPU bank through the installed sink; then run the M4 feedback test."""
from pathlib import Path
import sys
from build_nes_resident1245 import contents,cart
from test_nes_restart1244 import check
from measure_nes_aperture1164 import once


def prepare(tb,board):
    rom=cart(contents(board))
    (tb.parent/"expect.hex").write_text("".join(f"{v:02x}\n" for v in rom))
    s=once(tb.read_text()," bit clk=0"," bit romsel=1; reg [7:0] rom[0:32767];\n bit clk=0")
    assert s.count(".romsel_n(1'b1)")==2
    s=s.replace(".romsel_n(1'b1)",".romsel_n(romsel)")
    s=once(s,"if(a>=24'h400000)", "if(a>=24'h400000 && romsel)")
    s=once(s,"  // Put an unretired BEGIN", """  $readmemh("expect.hex",rom);
  romsel=0;
  for(i=0;i<32768;i++)fetch('h8000+i,rom[i]);
  romsel=1;
  $display("ROM1245 reads=32768");
  // Put an unretired BEGIN""")
    tb.write_text(s)


if __name__=="__main__":
    check(*map(Path,sys.argv[1:5]),prepare=prepare)
