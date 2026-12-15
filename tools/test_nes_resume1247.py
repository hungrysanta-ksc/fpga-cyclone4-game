# SPDX-License-Identifier: MIT
"""Journal re-entry with RTL map readback against four-cycle SRAM."""
from pathlib import Path
import sys,shutil
from test_nes_sram1211 import run_process
from test_nes_resident1245 import once

def check(out,q,b,arm):
    out=out.resolve()
    out.mkdir()
    tb=Path("tests/nes-functional")
    for name in ("nes_resume1247.sv","resume1247_tb.sv","window1207_bus.svh"):
        shutil.copy(tb/name,out)
    journal(b,out)
    raw=(b.parents[2]/"nes-share1184/source02/cold.bin").read_bytes()
    images=[bytearray() for _ in range(3)]
    for row in (arm/"egress.tsv").read_text().splitlines():
        p=bytes.fromhex(row.split("\t")[0])
        if p[:2]==bytes([2,2]):
            image=images[int.from_bytes(p[8:10],"little")-1]
            assert len(image)==int.from_bytes(p[10:12],"little")
            assert len(p)-16==int.from_bytes(p[12:14],"little")
            image+=p[16:]
    assert b"".join(images)==raw[:3*4096]
    (out/"pages.hex").write_text(b"".join(images).hex(" "))
    words=[]
    for g in range(3):
        for y in range(29):
            def cell(c):return (c//32)*1024+32*y+c%32
            def value(c):
                at=g*4096+cell(c)*2
                return int.from_bytes(raw[at:at+2],"little")
            first,=[i for i in range(64) if value(i) and not value((i-1)%64)]
            for i in range(33):
                col=(first+i)%64
                words.append(f"{cell(col):03x}{value(col):04x}")
    (out/"words.hex").write_text("\n".join(words)+"\n")
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
      wd=Path(tmp)
      for f in out.iterdir():shutil.copy(f,wd)
      for exe,args in [("vlib",["work"]),("vlog",["-sv",*[f.name for f in out.glob("*.sv")]]),
                   ("vsim",["-c","resume1247_tb","-do","run -all; quit -f"])]:
        log=run_process(q/(exe+".exe"),args,wd,out/(exe+".log"),150)
    assert "PASS1247" in log and "** Fatal:" not in log


def journal(b,out):
    history=(b/"nes_history1211.sv").read_text()
    history=once(history,"input wire clk,","input wire seed,clk,")
    history=once(history,"wire backed=parent","wire backed=seed || parent")
    (out/"nes_history1211.sv").write_text(history)
    src=(b/"nes_split1204.sv").read_text()
    (out/"nes_split1204.sv").write_text(once(src,"if(reset)begin active","if(reset||stop)begin active"))
    s=(b/"nes_window1207.sv").read_text()
    s=once(s," output wire hreq", """ input wire cold_commit,proof_valid,input wire [7:0] proof_byte,
 input wire [11:0] proof_offset,output wire proof_take,
 input wire [15:0] cold_owner,output wire permit,bad,
 output wire hreq""")
    s=once(s,"wire room=pending<128;","wire seed,complete,accepted;wire room=seed||pending<128;")
    s=once(s,"wire fence=receipt && echoed==15;","wire fence=seed?complete:receipt && echoed==15;")
    s=once(s,"nes_history1211 rows(.bad(bad_row),.*);","""wire row_req;
   wire [12:0] row_addr;
   assign hreq=proof_req || row_req;
   assign haddr=proof_req ? proof_addr : row_addr;
   nes_history1211 rows(.bad(bad_row),.haddr(row_addr),.hreq(row_req),.*);""")
    s=once(s,"wire ack=alive", """wire proof_req;
 wire [12:0] proof_addr;
 nes_resume1247 resume(.failed(!alive || rejected),.seal(complete),.accept(accepted),.*);
 wire ack=seed ? accepted : alive""")
    (out/"nes_window1207.sv").write_text(s)


if __name__=="__main__":check(*map(Path,sys.argv[1:]))
