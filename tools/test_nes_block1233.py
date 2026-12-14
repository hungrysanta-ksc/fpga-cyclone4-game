# SPDX-License-Identifier: MIT
"""Time D2 by D1 payload and restoration class on the shared bus."""
import test_nes_receipt1232 as prior
from replay_nes_receipt1232 import ROOT as CONTROL

ROOT=CONTROL.parent/"nes-window1233"

# Pacing in the host testbench only. D2 itself still requires successful
# decoding, CRC and the native transfer callback. No title or frame ID.
GAPS="""
 function automatic integer wait33(input integer part,input integer n);
   begin
     wait33=9216;
     case(part)
       1: if(n==251) wait33=8064;
       2: if(n>=139 && n<=183 && (n-139)%22==0) wait33=4864+20*n;
       3: if(n==48 || n==60) wait33=1344+24*n;
       4: if(n==12) wait33=1536;
       default: wait33=9216;
     endcase
   end
 endfunction
"""


def inputs(wd,b):
    prior.inputs(wd,b)
    path=wd/"sram1211_input.svh"
    path.write_text(prior.parent.prior.patch(path.read_text(),
        (" integer origin32;",GAPS+" integer origin32;"),
        ("else repeat(9216)","else repeat(wait33(j14,off14))")))


if __name__=="__main__":
    tb=prior.parent.prior
    tb.ROOT=ROOT
    # The legacy schedule generator is a control. The active host and
    # linked packet checks use the 1232 trace and executable.
    tb.ELF=prior.parent.ELF
    tb.inputs=inputs
    tb.run()
