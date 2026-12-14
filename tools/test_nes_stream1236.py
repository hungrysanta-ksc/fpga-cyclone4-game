# SPDX-License-Identifier: MIT
"""Replay linked ARM arrivals across all six captures on the shared SPI pins."""
import test_nes_restore1235 as prior
from arm_nes_stream1236 import ROOT,issue

tb=prior.prior.block.prior.parent.prior


def inputs(wd,b):
    prior.inputs(wd,b)
    mode="retry" if tb.CPU.name=="cpu01" else "normal"
    journal=issue(mode,6)
    assert journal==issue(mode,24)
    # Sequence number only. No internal ready or generation signal can
    # release a transaction. SV still obeys each real D0 reply.
    pins=[pin for frame in journal.values() for pin in frame]
    dispatch="\n".join(f'         {j}:begin if(op!={op})$fatal(1,"opcode"); until32({t}); end'
                       for j,(op,t) in enumerate(pins))
    p=wd/"sram1211_input.svh"
    s=tb.patch(p.read_text(),
        (" task automatic io32", " integer next36=0; bit issue36=0;\n task automatic io32"),
        ("     start14=cycles;\n     xfer14(op,len,arg);","""     if(issue36)begin
       case(next36)
"""+dispatch+"""
         default:$fatal(1,"extra transfer");
       endcase
       next36++;
     end
     start14=cycles;
     xfer14(op,len,arg);"""),
        ("     origin32=base;","     issue36=0;origin32=base;"),
        ("if(tries26==3)service28(3);","if(tries26==3)begin service28(3);issue36=1;end"),
        ("until32(249600+tries26","if(!issue36)until32(249600+tries26"),
        ("repeat(1792)@(negedge clk);\n         io32","if(!issue36) repeat(1792)@(negedge clk);\n         io32"),
        ("else repeat(1664)","else if(!issue36)repeat(1664)"),
        ("else repeat(wait33","else if(!issue36)repeat(wait33"),
        ("if(retired28!=6 || out_fault)",f"if(next36!={len(pins)} || retired28!=6 || out_fault || receiver_fault)"))
    assert s.count("repeat(1280)@(negedge clk);")==3
    p.write_text(s.replace("repeat(1280)@(negedge clk);","if(!issue36)repeat(1280)@(negedge clk);"))


if __name__=="__main__":
    tb.ROOT=ROOT
    tb.ELF=prior.prior.block.prior.parent.ELF
    tb.inputs=inputs
    tb.run()
