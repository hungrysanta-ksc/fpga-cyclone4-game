# SPDX-License-Identifier: MIT
"""Replay every linked CS. No service time is inferred from DUT ready."""
import test_nes_restore1235 as prior
from arm_nes_prefix1237 import ROOT,predict

tb=prior.prior.block.prior.parent.prior


def inputs(wd,b):
    prior.inputs(wd,b)
    mode="retry" if tb.CPU.name=="cpu01" else "normal"
    journal=predict(mode,6)
    assert journal==predict(mode,24)
    pins=[pin for row in journal.values() for pin in row]
    dispatch="\n".join(f'         {i}:begin if(op!={op})$fatal(1,"opcode"); until32({t}); end'
                       for i,(op,t) in enumerate(pins))
    p=wd/"sram1211_input.svh"
    s=p.read_text()
    # Service and input use the same, ordered sequence of select edges.
    a=s.index("     repeat(slot==1 ?")
    b=s.index("     start_tx=cycles;",a)
    s=s[:a]+"     issue37(slot==1 ? 225 : 224);\n"+s[b:]
    s=tb.patch(s,
        (" task automatic io32",""" integer next37=0;
 task automatic issue37(input integer op);
     begin
       case(next37)
"""+dispatch+"""
         default:$fatal(1,"extra transfer");
       endcase
       next37++;
     end
 endtask
 task automatic io32"""),
        ("     start14=cycles;\n     xfer14(op,len,arg);",
         "     issue37(op);\n     start14=cycles;\n     xfer14(op,len,arg);"),
        ("     until32(219000);",""),
        ("           until32(249600+tries26*11400+(tries26>=5 ? 2040 : 0));",""),
        ("if(retired28!=6 || out_fault)",f"if(next37!={len(pins)} || retired28!=6 || out_fault || receiver_fault)"))
    # Do not pad any D1, D2, D3 or D0. Still check the returned token,
    # prepare bit, actual wire length and all acknowledgements.
    s=tb.patch(s,
        ("         end else repeat(1280)@(negedge clk);","         end"),
        ("       if(j14==0)until32(221900);\n       else repeat(1664)@(negedge clk);",""),
        ("       if(j14==0)until32(245620);\n       else repeat(wait33(j14,off14))@(negedge clk);",""),
        ("       if(j14==0)until32(249600-1288);\n       else repeat(1280)@(negedge clk);",""),
        ("         repeat(1792)@(negedge clk);",""),
        ("         repeat(1280)@(negedge clk);",""))
    p.write_text(s)


if __name__=="__main__":
    tb.ROOT=ROOT
    # The background schedule oracle runs its original pinned firmware.
    # The CS journal uses the new full link, also checked against replies.
    tb.ELF=prior.prior.block.prior.parent.ELF
    tb.inputs=inputs
    tb.run()
