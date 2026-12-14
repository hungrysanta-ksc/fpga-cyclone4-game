# SPDX-License-Identifier: MIT
"""Exercise the checked native decoder with shorter post-D1 reservations."""
import test_nes_offer1234 as prior

ROOT=prior.ROOT.parent/"nes-window1235"


def inputs(wd,b):
    prior.inputs(wd,b)
    p=wd/"sram1211_input.svh"
    p.write_text(prior.block.prior.parent.prior.patch(p.read_text(),
        ("wait33=8064;","wait33=6464;"),
        ("wait33=4864+20*n;","wait33=3760+13*n;")))


if __name__=="__main__":
    tb=prior.block.prior.parent.prior
    tb.ROOT=ROOT
    tb.ELF=prior.block.prior.parent.ELF
    tb.inputs=inputs
    tb.run()
