# SPDX-License-Identifier: MIT
"""Live 970..975 with backpressured SPI, D3 and a separate display receipt."""
from pathlib import Path
import sys, json
import test_nes_chain1225 as chain
from test_nes_chain1225 import TB,game
from test_nes_local1220 import P

def patch(s,*pairs):
    for a,b in pairs:
        assert s.count(a)==1,a
        s=s.replace(a,b)
    return s

feedback=None
exact=False

def inputs(wd,b):
    chain.inputs(wd,b,feedback and feedback.parent/"cpu01")
    p=wd/"sram1211_input.svh"
    spi=(TB/"host1214.svh").read_text().split(" initial begin")[0]
    # Convert 1214 scaled units to ps. Same 84 MHz arm and mode 0 pins.
    spi=spi.replace("#42.955;","#200000;").replace("#41.236;","#192000;").replace("#429.546;","#2000000;")
    if exact:
        # Log every request and reply, including empty and post-pop status.
        spi=patch(spi,("     if(receiver_fault", """     $fwrite(logfd,"BUS %0d %0d %0d ",g14,start14,cycles);
     for(j=0;j<n;j++)$fwrite(logfd,"%02h",tx14[j]);
     $fwrite(logfd," ");
     for(j=0;j<n;j++)$fwrite(logfd,"%02h",reply14[j]);
     $fdisplay(logfd,"");
     if(receiver_fault"""))
    spi+=(TB/"pin1226.svh").read_text().replace("EXACT_RETRY",str(int(exact)))
    p.write_text(patch(p.read_text(),
        (" nes_native_queue1191 fifo1211",spi+"\n nes_native_queue1191 fifo1211"),
        (".host_ready(1'b1),",""),("if(host_valid)","if(host_valid && host_ready)")))
    # Six warm generations renumbered to 1..6. Size and token are read
    # from D0, not taken from the old recording.
    trace=P/"nes-window1217/receiver.txt"
    # The first pass uses the original instruction gaps. Rebind each
    # transaction to the linked receiver's cost on the live D1 payload.
    correction={}
    if feedback:
        report=json.loads(feedback.read_text())
        correction={int(g):iter(row["arm_gap_deltas"]) for g,row in report["frames"].items()}
        assert sorted(correction)==list(range(970,976))
    with (wd/"host.txt").open("w") as fp:
        for line in trace.read_text().splitlines():
            if not line.startswith(tuple(f"{g} " for g in range(970,976))):
                continue
            row=list(map(int,line.split()))
            if feedback:
                row[5]+=next(correction[row[0]])
                assert row[5]>=0
            print(*row,file=fp)
    assert not any(list(d) for d in correction.values())

def bench(board):
    s=patch(chain.bench(board),
        (".ack_valid(popped==pushed)",".ack_valid(ack_in)"),
        (".ack_accept(1'b1),.ack_generation(query_generation)",".ack_accept(source_yes),.ack_generation(source_g)"),
        ("popped!=pushed || qreads!=qwrites || ","receiver_fault || "),
        ("   $fclose(logfd);","""   while(!host_done)step();
   if(popped!=pushed || qreads!=qwrites || qmem_fault || receiver_fault || export_error)
     $fatal(1,"final drain");
   $display("PASS1226 %d %d %d %d %d",pushed,popped,peak_records,bytes14,status14);
   $fclose(logfd);"""),
        (".ppu_ce(tap_ce && playing)",".ppu_ce(tap_ce && playing && g<=975)"),
        ("   if(playing && tap_ce && scanline>=191","""   if(live && frame.row_commit && frame.row_patched && REPORT_PATCH)
     $fdisplay(logfd,"PATCH %d %d",frame.committed_row,frame.row_slot);
   if(live && tap_ce && scanline>=8 && scanline<232 && cycle<264)
     $fdisplay(logfd,"X %d %d %h %h",scanline,cycle,color,emphasis);
   if(playing && tap_ce && scanline>=191"""))

    s=s.replace("REPORT_PATCH","1" if feedback else "0")
    if feedback:
        # Check the exact post-CE edge sampled by nes_patch_capture181.
        s=patch(s,("if(live && tap_ce && scanline>=8","if(live && frame.pixels.ce_after && scanline>=8"))
    return s

if __name__=="__main__":
    chain.out_base=P/"nes-window1225"
    chain.split.align=True
    game.bootstrap=chain.split.shifted
    game.SV=game.SV+["nes_native_mailbox165.sv","nes_native_export203.sv","nes_native_queue1191.sv",
                     "nes_sram1211.sv","nes_native_spi165.sv","nes_input_times1035.sv"]
    game.physical=inputs
    game.bench=bench
    if sys.argv[-1]=="--pins":
        exact=True
        sys.argv.pop()
        assert len(sys.argv)==6
    if len(sys.argv)==6:
        feedback=Path(sys.argv[5])
    game.run(*map(Path,sys.argv[1:5]))
