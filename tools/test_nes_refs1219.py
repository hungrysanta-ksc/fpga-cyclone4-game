# SPDX-License-Identifier: MIT
"""Exercise generation-qualified E9 references and full legacy packet recovery."""
import shutil
import sys
import tempfile
from pathlib import Path
import test_nes_late1215 as late
from test_nes_sram1211 import TB, P, bench, run_process
from test_nes_stream1206 import collect
from build_nes_verify1183 import replace


def guards(out,questa,board):
    def with_gen(wd):
        bench(wd)
        replace(wd/"window1207_guard_tb.sv",[(" reg clk=0"," wire [15:0] ref_gen;\n reg clk=0")])
    with tempfile.TemporaryDirectory() as tmp:
        late.TB=Path(tmp)
        for name in ("late1215_tb.sv","queue1211_tb.sv","host1214.svh","window1207_bus.svh"):
            shutil.copy(TB/name,late.TB)
        replace(late.TB/"late1215_tb.sv",[(" nes_window1207 #"," wire [15:0] ref_gen;\n nes_window1207 #")])
        late.bench=with_gen
        late.test(out,questa,board,True)


def cases(wd,source):
    frames,needed=collect(source)
    count=pixels=0
    with (wd/"requests.txt").open("w") as f:
        for g,(commands,*_) in frames.items():
            print(g,len(commands)-1,file=f)
            for at,k,s,t,m in commands[1:]:
                _,payload=needed[g][k,s]
                print(k,s,t,m,len(payload),*payload,file=f)
                count+=1
                pixels+=len(payload)
    return count,pixels


def test(out,questa,board,source):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="slot1219-") as tmp:
        wd=Path(tmp)
        def sim(tool,args,label):
            return run_process(questa/(tool+".exe"),args,wd,out/(label+".log"),300)
        modules="nes_domain_reset124 nes_capture_lease201 nes_native_mailbox206 nes_e9_scan914 nes_plan_batch206 nes_tile205 nes_stream1206 nes_side1210 nes_history1211 nes_split1204 nes_window1207 nes_port1207".split()
        files=[m+".sv" for m in modules]
        for name in files:
            shutil.copy(board/name,wd)
        shutil.copy(P/"nes-board1183/tiles02/chr.hex",wd)
        count,pixels=cases(wd,source)
        for name in ("slot1219_tb.sv","plan569_tb.sv"):
            files.append(name)
            shutil.copy(TB/name,wd)
        # The 14-bit tile engine fetches one alternate tag synchronously.
        replace(wd/"plan569_tb.sv",[
            ("wire [12:0] plan_tag;wire [103:0] plan_alt_tags;",
             """wire [13:0] plan_tag,hint_tag;wire [111:0] plan_alt_tags;
 wire hint,plan_closed,witness_host,witness_reject,plan_short,ref_req;
 wire [6:0] ref_idx;wire [7:0] hint_mask;reg [2:0] next_alt_row=0;"""),
            (".active(1'b1)", """.active(1'b1),.hint_ready(1'b1),.early_read(1'b0),.ref_wait(1'b0),
 .ref_gen(16'd954),.ref_word(32'd0),.ref_live(1'b0)"""),
            ('if(plan_alt_tags[i*13+:13]!==slot-1+16+i*2)$fatal(1,"alt payload");',
             """begin next_alt_row=i;@(negedge nes_clk);
      if(plan_alt_tags[13:0]!==slot-1+16+i*2)$fatal(1,"alt payload");end""")])
        sim("vlib",["work"],"library")
        sim("vlog",["-sv",*files],"compile")
        for top,marker in (("plan569_tb","PASS569"),("slot1219_tb",f"PASS1219 precommit refs {count} pixels {pixels}")):
            for shift in (0,1):
                log=sim("vsim",["-c",top,*(["+SHIFT"] if shift else []),"-do","run -all; quit -f"],top+str(shift))
                assert marker in log and "** Fatal:" not in log


if __name__=="__main__":
    dest,bin_dir,inputs,source=map(Path,sys.argv[1:5])
    test(dest,bin_dir,inputs,source)
    if sys.argv[5:]!=["--refs-only"]:
        guards(dest/"guard",bin_dir,inputs)
