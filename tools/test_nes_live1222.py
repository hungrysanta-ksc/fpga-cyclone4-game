# SPDX-License-Identifier: MIT
"""Simultaneous real NES execution and deferred physical CHR service."""
from pathlib import Path
import re
import shutil
import sys
import tempfile
from nes_functional import VHDL,SV
from test_nes_ppu1221 import physical,TB,hw,sha,ROM_SHA


def diagnostic():
    # 6502 reset program. Initialize CHR banks 0/1 and a repeating nametable.
    # Enable a looping DMC sample at $c000. No sprite DMA or injected requests.
    code=bytearray.fromhex("78 d8 a2 ff 9a")
    def store(addr,val):
        code.extend((0xa9,val,0x8d,addr&255,addr>>8))
    for i in range(6):
        store(0x8000,i)
        store(0x8001,(0,2,4,5,6,7)[i])
    store(0x4010,0x4f)
    store(0x4012,0)
    store(0x4013,0xff)
    store(0x4015,0x10)
    code.extend(bytes.fromhex("2c 02 20 10 fb"))
    # Initialize primary OAM through the live CPU port, including offscreen
    # sprites. Never let an X in startup RAM choose a CHR address.
    store(0x2003,0)
    code.extend(bytes.fromhex("a2 00 a9 ff 8d 04 20 e8 d0 fa"))
    store(0x2006,0x20)
    store(0x2006,0)
    for _ in range(4):
        code.extend(bytes.fromhex("a2 00 8a 29 0f 8d 07 20 e8 d0 f7"))
    store(0x2005,0)
    store(0x2005,0)
    store(0x2000,0)
    store(0x2001,0x0a)
    code.extend((0x4c,len(code),0xe0))
    bank=bytearray([0xea])*8192
    bank[:len(code)]=code
    bank[-6:]=bytes.fromhex("00 e0 00 e0 00 e0")
    return bank*32


def bench(b):
    s=(TB/"local1220_tb.sv").read_text()
    header=(TB/"live1222.svh").read_text()
    # Connect only named nets. Some Questa versions reject unmatched
    # outputs in .* even when these are deliberately left unobserved.
    for name,path in (("console","nes_probe"),("local_memory","nes_checkpoint_memory"),("service","nes_rom_service")):
        end=header.index(".*);",header.index(" "+name+"("))
        inst=header[header.index(" "+name+"("):end]
        ports=(b/(path+".sv")).read_text().split(");")[0]
        signals="cpumem_addr cpumem_din cpumem_dout cpumem_read cpumem_write ppumem_addr ppumem_din ppumem_dout ppumem_read ppumem_write init_done external_cpu_data external_ppu_data native_fill_slot tap_ce native_bg_low native_obj_low native_obj_valid native_display_mask game148_hint_physical game147_prefetch_hint game160_restart_hint rom_cpu_address_valid rom_ppu_address_valid rom_cpu_sample cycle scanline".split()
        conn=[f".{x}({x})" for x in signals if re.search(r"\b"+x+r"\b",ports) and "."+x+"(" not in inst]
        header=header[:end]+",".join(conn)+header[end+2:]
    s=s[:s.index(" wire core_request=")]+header+s[s.index(" nes_direct206 dut"):]
    s=s[:s.index(" integer fd,")]+(TB/"run1222.svh").read_text()
    s=s.replace(".cap_start(1'b0),.cap_seal(1'b0),.cap_sample(1'b0),.cap_generation(gen),.cap_address(18'd0),.cap_data(8'd0)",
        """.cap_start(go && live),.cap_seal(sealed_now),.cap_sample(sample && live && !sealed_now),
        .cap_generation(gen),.cap_address(ppumem_addr[17:0]),.cap_data(planes)""")
    s=s.replace(".core_safe(1'b1)",".core_safe(core_safe)").replace(
        "mem_request && mem_ready && mem_address[21]","dut.source.shared_req && dut.source.shared_ready")
    return s


def run(out,questa,b,game):
    assert sha(game)==ROM_SHA
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="live1222-") as tmp:
        wd=Path(tmp)
        def sim(tool,args,label):
            return hw.run_process(questa/(tool+".exe"),args,wd,out/(label+".log"),900)
        (wd/"prg.hex").write_text(diagnostic().hex("\n"))
        (wd/"chr.hex").write_text(game.read_bytes()[16+262144:].hex("\n"))
        physical(wd,b)
        names=SV+["cart_nrom.sv","nes_probe.sv","nes_checkpoint_memory.sv",
            "nes_local_memory.sv","nes_native_ciram165.sv"]+[name+".sv" for name in
            (*hw.MODULES[:4],"nes_domain_reset124","nes_direct206","nes_rom_service")]
        for name in VHDL+names:
            (wd/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copy(b/name,wd/name)
        shutil.copy(TB/"defer1222_tb.sv",wd)
        (wd/"live.sv").write_text(bench(b))
        sim("vlib",["work"],"lib")
        for i,name in enumerate(VHDL):
            sim("vcom",["-2008",name],"vhdl"+str(i))
        sim("vlog",["-sv","-mfcu","+define+LIVE1166",*names,"live.sv","defer1222_tb.sv"],"compile")
        check=sim("vsim",["-c","defer1222_tb","-do","run -all; quit -f"],"abort")
        assert "PASS1222 abort=7 restart=7" in check
        for lead,ps in ((6,3500),(24,0)):
            log=sim("vsim",["-c","-L","altera_mf_ver","local1220_tb",f"-gPHASE_PS={ps}","-do","run -all; quit -f"],f"live-{lead}")
            assert "PASS1222 live" in log


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
