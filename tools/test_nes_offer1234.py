# SPDX-License-Identifier: MIT
"""Observe SPI block sealing independently of the host's D0 schedule."""
import test_nes_block1233 as block

ROOT=block.ROOT.parent/"nes-window1234"

# The rows preceding COUNTS occupy the whole first block. Give the last
# empty interval 2040 extra ticks to complete the second block. Do not
# use any internal readiness signal to drive CS or skip a status check.
MONITOR="""
 always @(posedge spi.sealed)if(!reset)
   $display("OFFER1234 %0d %0d %0d %0d",cycles,spi.token,spi.used,g14);
 always @(posedge dst_clk)if(!reset && !spi.ss[1] && spi.sck[1] &&
     !spi.prev_sck && spi.bit_count==7 && spi.cursor==511 && spi.incoming==8'hd0)
   $display("SAMPLE1234 %0d %0d %0d %0d",cycles,spi.token,spi.used,spi.available);
"""


def inputs(wd,b):
    block.inputs(wd,b)
    p=wd/"sram1211_input.svh"
    p.write_text(block.prior.parent.prior.patch(p.read_text(),
        (" integer origin32;",MONITOR+" integer origin32;"),
        ("until32(249600+tries26*11400);",
         "until32(249600+tries26*11400+(tries26>=5 ? 2040 : 0));")))


if __name__=="__main__":
    tb=block.prior.parent.prior
    tb.ROOT=ROOT
    tb.ELF=block.prior.parent.ELF
    tb.inputs=inputs
    tb.run()
