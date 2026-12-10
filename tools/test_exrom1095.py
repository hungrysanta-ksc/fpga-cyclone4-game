"""Exercise real game handlers on the board CPU with a controlled IRQ entry."""
from pathlib import Path
import re,subprocess,tempfile,sys
from prepare_exrom1094 import ROOT,SRC,GAMES
from probe_exrom1086 import games,OUT as PRIOR,run_script
from prepare_exrom1086 import cartridge
from check_ff3_checkpoint_rtl import BIN

OUT=PRIOR.with_name("nes-cart1095")


def capture():
    for name,path in games().items():
        if name in GAMES:
            run_script(name,path,"exrom1095",OUT,START=dict(knight2=440,knight3=485,danpei2=310)[name])


def setup(name,raw,d):
    events=[tuple(int(x,16) for x in line.split()) for line in (OUT/f"{name}.trace").read_text().splitlines()]
    def collect(k):
        return {a:v for op,a,v in events if op==k}
    regs=collect(0)
    for k,file,length in [(2,"ram",2048),(3,"ex",1024),(4,"work",8192)]:
        data=collect(k)
        assert len(data)==length
        # Mesen's side-effect-free CPU memory view can return signed bytes.
        (d/f"{file}.hex").write_text(bytes(data[i]&255 for i in range(length)).hex("\n")+"\n")
    image=raw[16:];prg=image[:-1048576]
    assert len(prg) in (524288,1048576)
    (d/"prg.bin").write_bytes(prg*(1048576//len(prg)))
    (d/"chr.bin").write_bytes(image[-1048576:])
    # Latch the last upper pair for each independent bank, including zero.
    banks={};upper=0
    for k,a,v in events:
        if k==0 and a==0x5130:upper=v
        if k==0 and 0x5120<=a<=0x512b:banks[a]=upper
    boot=bytearray([0x78])
    def store(a,v):
        boot.extend((0xa9,v,0x8d,a&255,a>>8))
    for a,v in sorted(regs.items()):
        if a in banks:store(0x5130,banks[a])
        store(a,v)
    store(0x5130,upper)
    store(0x2001,0x1e)
    r=collect(1)
    boot.extend([0xa2,(r[4]+3)&255,0x9a,0xa2,r[2],0xa0,r[3],0xa9,r[1],0x58])
    boot.extend([0x4c,len(boot)&255,128+(len(boot)>>8)])
    (d/"boot.hex").write_text(boot.ljust(2048,b"\xea").hex("\n")+"\n")
    bus=[(k,a,v) for k,a,v in events if k>=5]
    assert bus[0][:2]==(5,65534) and bus[1][:2]==(5,65535)
    expected=[f"{bus[1][2]:02x}{bus[0][2]:02x}"]
    read=False
    for k,a,v in bus:
        if k==5 and a==0x5204:
            assert v==192
            read=True
        if k==6 and 0x5100<=a<=0x5fff:
            expected.append(f"{a:x} {v:x}")
            if read and a==0x5204:break
    assert read and expected[-1].startswith("5204 ")
    (d/"writes.txt").write_text("\n".join(expected)+"\n")


def run(fix,board=None):
    label="hold" if fix else "base"
    with tempfile.TemporaryDirectory(prefix="irq1095-") as td:
        d=Path(td)
        def call(exe,*args,job=""):
            log=OUT/f"{label}-{job or exe}.log"
            with log.open("wb") as stream:
                res=subprocess.run([BIN/(exe+".exe"),*args],cwd=d,timeout=300,stdout=stream,stderr=subprocess.STDOUT)
            text=log.read_text(errors="replace")
            if res.returncode or "** Error" in text or "** Fatal" in text:raise RuntimeError(log.name)
            return text
        src=board or SRC
        qsf=(src/"board.qsf").read_text()
        call("vlib","work")
        call("vcom","-2008",*[src/f for f in re.findall(r"^set_global_assignment -name VHDL_FILE (rtl/\S+)",qsf,re.M)])
        files=[src/f for f in re.findall(r"^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)",qsf,re.M)]
        (d/"imports.sv").write_text("import regs_savestates::*;")
        cart=(src/"cart_nrom.sv").read_text() if board else cartridge(hold_status=fix)
        (OUT/f"{label}.sv").write_text(cart)
        extra=["+define+CAPTURE1096",*[src/(n+".sv") for n in ("nes_native_planes165","nes_native_compact181","nes_native_frame201","nes_native_raster181","nes_patch_capture181","nes_patch_rows181")]] if board else []
        call("vlog","-mfcu","-sv",files[0],"imports.sv",*files[1:],ROOT/"rtl/nes_exrom_voyage1073.sv",
             OUT/f"{label}.sv",src/"nes_probe.sv",*extra,ROOT/"tests/nes-functional/exrom1095_irq.sv")
        for name,p in games().items():
            if name not in GAMES:continue
            setup(name,p.read_bytes(),d)
            log=call("vsim","-c","-L","altera_mf_ver","-suppress","3009","exrom1095_irq",
                     "+fixed" if fix else "+old","-do","onerror {quit -code 1};run -all;quit -f",job=name)
            assert "# PASS " in log


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    if "--capture" in sys.argv:capture()
    else:
        if "--fixed" not in sys.argv:run(False)
        run(True)
