"""Exercise the real SPI checkpoint endpoint and physical reader together."""
import re,struct,subprocess,tempfile,zlib,sys
from pathlib import Path
from prepare_cart1155 import BOARD,PRIOR,OUT,rom
from replay_cart1088 import bench,TESTS,BIN

SLOT=Path.home()/'Downloads/f6e5c1a7-100000-1a-Dragon Bal.nsv'
def user_slot():
    data=SLOT.read_bytes()
    assert len(data)==22316
    assert struct.unpack('<9I',data[:36])==(0x5353454e,1,0xf6e5c1a7,0x100000,1,22280,1,zlib.crc32(data[36:]),zlib.crc32(data[:32]))
    return data[36:]

def slot_arm(root,mode):
    from check_ff12_slot1066 import boot,install,load,fat16
    from package_nes_kirby1027 import digest
    disk=fat16()
    def start():
        m=boot(root,mode,disk,rom('zrev').name)
        m.rom(0xf6e5c1a7)
        for name,data in [('nes_board_id',bytes([0xb7])),('nes_cart_battery',bytes([2])),
                          ('nes_cart_bytes',struct.pack('<I',0x100000))]:
            m.u.mem_write(m.sym[name],data)
        m.state=bytearray(22280)
        m.battery=bytearray(8192)
        return m
    install(start(),SLOT.read_bytes(),SLOT.name)
    m=start()
    assert load(m,0) and not m.flags and not m.writes and m.state==user_slot()
    return digest(m.state)

def source():
    return (PRIOR/'zrev50-gameplay.bin').read_bytes()

def testbench(board):
    t=bench(board).replace(".chr_plane1(plane1),","")
    t=t.replace("WORDS=2658","WORDS=2785").replace("prg[0:262143]","prg[0:524287]").replace("prg[p[17:0]]","prg[p[18:0]]").replace("pattern[{p[17:4]","pattern[{p[18:4]").replace("pattern[0:131071]","pattern[0:524287]")
    t=t.replace("nes_probe core(","wire state_push; wire [7:0] state_byte;\n nes_probe core(.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),")
    t=t.replace(".stream_write(put)",".state_push(state_push),.state_byte(state_byte),.stream_write(put)")
    t=t.replace(".cpumem_addr(ca),.cpumem_read(cr),.cpu_sample",".cpumem_addr({ca[24:20],1'b0,ca[18:0]}),.cpumem_read(cr),.cpu_sample")
    t=t.replace("core.core.multi_mapper.cartridge.state!==checkpoint[33][31:0] || ","")
    t=t.replace("repeat(10500000)","repeat(18000000)")
    return t.replace('   $display("FF3 restored','   if($countones(colors)<2)$fatal(1,"blank");\n   $display("Z2 restored')

def run(old,user=False):
    board=PRIOR/'m5z' if old else BOARD
    raw=rom("zrev").read_bytes()
    data=user_slot() if user else source()
    assert len(data)==22280 and zlib.crc32(raw)==0xf6e5c1a7
    with tempfile.TemporaryDirectory(prefix="cart1155-") as folder:
        work=Path(folder)
        (work/"tb.sv").write_text(testbench(board))
        (work/"imports.sv").write_text("import regs_savestates::*;")
        (work/"prg.bin").write_bytes(raw[16:524304])
        (work/"chr.bin").write_bytes(raw[524304:])
        (work/"slot.hex").write_text("".join(f"{x:016x}\n" for x, in struct.iter_unpack("<Q",data)))

        def tool(name,*args):
            log=OUT/(('slot-' if user else '')+f"{choice}-{name}.log")
            with log.open("wb") as f:
                rc=subprocess.run([BIN/(name+".exe"),*args],cwd=work,stdout=f,stderr=subprocess.STDOUT,timeout=3600)
            result=log.read_text(errors="replace")
            if rc.returncode or "** Error" in result or "** Fatal" in result:
                raise RuntimeError(result[-1500:])
            return result

        choice="old" if old else "new"
        qsf=(board/"board.qsf").read_text()
        tool("vlib","work")
        tool("vcom","-2008",*[board/n for n in re.findall(r"^set_global_assignment -name VHDL_FILE (rtl/\S+)",qsf,re.M)])
        files=re.findall(r"^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)",qsf,re.M)
        files+="cart_nrom.sv nes_probe.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_checkpoint_spi.sv nes_rom_service.sv nes_native_arbiter165.sv nes_rom_physical.sv nes_exrom_voyage1073.sv".split()
        tool("vlog","-mfcu","-sv","+define+FF3_FITTED",board/files[0],"imports.sv",*[board/n for n in files[1:]],"tb.sv")
        for choice in (["old"] if old else ["cancel","full"]):
            result=tool("vsim","-c","-L","altera_mf_ver","-suppress","3009","ff3_checkpoint_tb","+"+choice,"+move_up","-do","onerror {quit -code 1}; run -all; quit -f")
            assert ("# REPRO " if old else "# PASS ") in result,result[-500:]

if __name__=='__main__':
    for mode in sys.argv[1:] or ['old','new','slot-old','slot-new']:run(mode.endswith('old'),mode.startswith('slot-'))
