# SPDX-License-Identifier: MIT
"""Use linked receiver instruction gaps with live SPI and a shared history port."""
from pathlib import Path
import binascii
import sys
import shutil
from test_nes_input1195 import Receiver,reset,CANDIDATE,WIRE,read_blocks,sha,WIRE_HASH
from test_nes_compact1213 import simulate,paired,replace
from test_nes_window1207 import TB


def schedule(path):
    assert sha(WIRE)==WIRE_HASH
    frames=read_blocks(WIRE)
    cpu=Receiver(CANDIDATE)
    reset(cpu)
    cpu.blocks=[b""]
    cpu.prepared=False
    assert cpu.poll() and cpu.events[0]["op"]=="D0"
    idle=cpu.insns
    reset(cpu)
    gap=token=0
    with path.open("w") as log:
        for g,blocks in frames.items():
            m=cpu.measure(g,blocks)
            events=[]
            j=0
            for block in m["blocks"]:
                prev=0
                for e in block["events"]:
                    op=int(e["op"],16)
                    gap+=e["i"]-prev
                    events.append((g,j,op,e["n"],token if op==210 else g-904 if op==211 else 0,gap))
                    if op==210:
                        token+=1
                        j+=1
                    gap=0
                    prev=e["i"]
                gap+=block["end_i"]-prev
            gap+=m["consume_i"]
            assert j==len(blocks)
            for i,row in enumerate(events):
                _,j,op,n,_,_=row
                retry=idle if op==208 and i+1<len(events) and events[i+1][2]==209 else 0
                print(*row,retry,file=log)
                if op==209:
                    b=blocks[j]
                    assert len(b)+3==n
                    print((b+binascii.crc_hqx(b,65535).to_bytes(2,"big")).hex(" "),file=log)


def connect(wd,sources):
    for unit in ("nes_geometry_sender653","nes_native_spi165","nes_input_times1035"):
        name=unit+".sv"
        shutil.copy(board/name,wd)
        sources.append(name)
    shutil.copy(TB/"host1214.svh",wd)
    shutil.copy(cache,wd/"host.txt")
    paired(wd,sources)
    replace(wd/"sram1211_input.svh",[
        (".host_ready(1'b1)",".host_ready(host_ready)"),
        (" reg dst_clk=0;",' reg dst_clk=0;\n ' + chr(96) + 'include "host1214.svh"'),
        ("if(host_valid)begin","if(host_valid && host_ready)begin")])
    driver=wd/"driver.sv"
    s=driver.read_text().replace(".ack_valid(1'b1),.ack_accept(1'b1)",".ack_valid(ack_in),.ack_accept(source_yes)")
    s=s.replace(".ack_generation(query_generation)",".ack_generation(source_g)")
    s=s.replace("wait(popped==pushed);","wait(host_done && popped==pushed);")
    s=s.replace("origin=ticks;seal_at", '$display("BEGIN1214 %0d %0d",f,ticks);origin=ticks;seal_at')
    driver.write_text(s.replace("origin,ticks=0,seal_at","origin,seal_at")
                       .replace("module geometry230_tb;","module geometry230_tb;\n integer ticks=0;"))


if __name__=="__main__":
    out,questa,board=map(Path,sys.argv[1:])
    cache=out.parent/"receiver.txt"
    if cache.exists():
        # Never reuse a truncated schedule or a different linked image.
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            again=Path(tmp)/"receiver.txt"
            schedule(again)
            assert sha(again)==sha(cache)
    else:
        schedule(cache)
    simulate(out,questa,board,False,connect)
