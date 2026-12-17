# SPDX-License-Identifier: MIT
"""Check E1 framing and replay the second Mesen run at the first run's SPI slots."""
import binascii
import re
import shutil
import sys
import tempfile
from pathlib import Path
import test_nes_service1218 as pair
from test_nes_sram1211 import bench,run_process,TB


def examples():
    for size in (0,1,21,238,239,240):
        data=bytearray([0xe1,2,5]+[0]*14)
        data[13]=size
        data.extend((j+7)&255 for j in range(size))
        data+=binascii.crc_hqx(data,65535).to_bytes(2,"big")
        yield 1,data
        for idx in (2,13,16,-2,-1):
            bad=bytearray(data)
            bad[idx]^=1
            yield 0,bad
        yield 0,data[:-1]
        # Zero preserves the zero CRC residue. Only exact length rejects it.
        yield 0,data+b"\x00"


def test(out,questa,board,cpu,src):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="sink1218-") as tmp:
        wd=Path(tmp)
        pair.prev.pace.pins.board=board
        pair.prev.pace.pins.cache=out.parent/"receiver.txt"
        pair.CPU=cpu
        bench(wd)
        pair.connect(wd,[])
        shutil.copy(TB/"sink1218_tb.sv",wd)
        log=(src/"capture.log").read_text()
        slots=re.findall(r"SERVICE1217 (\d+) (\d+) (\d+) \d+",log)
        assert len(slots)==138 and "PASS1207 capture" in log
        with (wd/"slots.txt").open("w") as f:
            for row in slots:
                print(*row,file=f)
        with (wd/"faults.txt").open("w") as f:
            for ok,data in examples():
                print(ok,len(data),data.hex(" "),file=f)
        def sim(exe,args,key):
            return run_process(questa/(exe+".exe"),args,wd,out/(key+".log"),600)
        sim("vlib",["work"],"library")
        sim("vlog",["-sv","nes_e0_store1194.sv","nes_sink_bus165.sv","nes_sink_spi165.sv",
                    "service1218.sv","sink1218_tb.sv"],"compile")
        for key,check in (("crc","E1 48"),("sink","both phases 69 receipts")):
            got=sim("vsim",["-c",key+"1218_tb","-do","run -all; quit -f"],key)
            assert "PASS1218 "+check in got


if __name__=="__main__":
    test(*map(Path,sys.argv[1:]))
