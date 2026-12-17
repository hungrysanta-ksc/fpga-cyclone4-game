# SPDX-License-Identifier: MIT
"""Replay bounded late and on-time SPI starts at the same D0 checkpoints."""
import sys
from test_nes_lead1230 import prior,ELF
from replay_nes_lead1230 import ROOT as CONTROL

ROOT=CONTROL.parent/"nes-window1231"
original=prior.inputs


def inputs(wd,board):
    original(wd,board)
    target=wd/"sram1211_input.svh"
    # 84 MHz driver, CS falling to DMA request 942 clocks. DMA completion
    # to CS rising 2031 clocks. Keep the existing rounded-up bit period.
    offset=2998 if prior.CPU.name=="cpu01" else 1698
    target.write_text(prior.patch(target.read_text(),
        ("repeat(851)@",f"repeat(slot==1 ? {offset} : 1698)@"),
        ("start_tx=cycles;\n     ss14=0;#200000;", "start_tx=cycles;\n     ss14=0;#11214286;"),
        ("#200000;ss14=1;#2000000;\n     $fwrite", "#24178572;ss14=1;\n     $fwrite"),
        ("cycles-t>3600","cycles-t>6400"),
        ("E1 CS rises just before tick 3500","E1 CS rises before the queue becomes readable")))


if __name__=="__main__":
    prior.ROOT=ROOT
    # Generate unchanged input gaps and output vectors from the control.
    # report_nes_handoff1231 verifies them again with the new runtime.
    prior.ELF=ELF
    prior.inputs=inputs
    prior.run()
