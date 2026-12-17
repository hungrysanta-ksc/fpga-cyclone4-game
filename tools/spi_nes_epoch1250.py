# SPDX-License-Identifier: MIT
"""Replay the observed queue on SPI. Verify every payload and CRC independently."""
import sys,shutil,tempfile,binascii,json
from pathlib import Path
from check_nes_epoch1250 import payload,W
from run_nes_input_arm1192 import crc
from test_nes_sram1211 import run_process

def cmd(op,number=0,arg=0):
    b=bytes([op])+number.to_bytes(3,"big")+bytes([arg,255-arg])
    return b+bytes([crc(b,8),165])

def run(out,q,core):
    out.mkdir()
    groups=[[] for _ in range(4)]
    for line in (core/"game-6.txt").read_text().splitlines():
        if line.startswith("INPUT "):
            _,page,data=line.split()
            groups[int(page)].append(int(data,16))
    for phase in ("6","24"):
        other=[line for line in (core/f"game-{phase}.txt").read_text().splitlines() if line.startswith("INPUT ")]
        assert other==[f"INPUT {p} {raw:024x}" for p,rows in enumerate(groups) for raw in rows]
    requests=[]
    sizes=[]
    expected=[]
    with (out/"input.txt").open("w") as f:
        for index,rows in enumerate(groups):
            gen=1+index%2
            if gen==1:tok=0
            print(len(rows),file=f)
            for raw in rows:print(f"{raw:024x}",file=f)
            bodies=list(payload(rows,gen))
            assert bodies[-1][:2]==b"\xe0\x03" and bodies[-2][-12:-10]==b"\xe0\x01"
            sizes.append([len(b) for b in bodies])
            for block,b in enumerate(bodies):
                requests.extend([cmd(208),bytes([209])+bytes(len(b)+2),cmd(210,tok)])
                expected.extend([(tok,len(b)),b,(tok,len(b))])
                tok+=1
                if block+2==len(bodies):
                    requests.append(cmd(211,gen,1))
                    expected.append((tok,0))
    (out/"wire.txt").write_text("".join(f"{len(t)} {t.hex(' ')}\n" for t in requests))
    with tempfile.TemporaryDirectory() as td:
        wd=Path(td)
        for n in ("input.txt","wire.txt"):shutil.copy(out/n,wd)
        sv=["nes_input_times1035.sv","nes_native_spi165.sv"]
        for n in sv:shutil.copy(W.parent/"nes-window1248/fit02/inputs"/n,wd)
        shutil.copy(Path("tests/nes-functional/spi1250_tb.sv"),wd)
        for tool,args in [("vlib",["work"]),("vlog",["-sv",*sv,"spi1250_tb.sv"]),
                          ("vsim",["-c","spi1250_tb","-do","run -all; quit -f"])]:
            log=run_process(q/(tool+".exe"),args,wd,out/(tool+".log"),150)
        shutil.copy(wd/"rx.txt",out)
        assert "SPI1250 PASS" in log and "** Fatal:" not in log
    for line,t,e in zip((out/"rx.txt").read_text().splitlines(),requests,expected,strict=True):
        op,data=line.split()
        rx=bytes.fromhex(data)
        assert int(op,16)==t[0]
        if t[0]==209:assert rx==e+binascii.crc_hqx(e,65535).to_bytes(2,"big")
        else:
            assert rx[0]==214 and rx[-1]==crc(rx[:6],8) and not rx[1]&128
            assert int.from_bytes(rx[2:4],"big")==e[0]
            if t[0]!=211:assert rx[1]&1 and (int.from_bytes(rx[4:6],"big")&511)==e[1]
    (out/"blocks.json").write_text(json.dumps(sizes))
    print(len(requests),[sum(row) for row in sizes])
if __name__=="__main__":run(*map(Path,sys.argv[1:]))
