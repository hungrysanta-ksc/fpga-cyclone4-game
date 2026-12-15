# SPDX-License-Identifier: MIT
"""Check both halves of the STOP handoff at the same profile and timer offset."""
from report_nes_live1264 import (BASE,ELF,board,bus,digest,lab,phase,profile,read)
from arm_nes_menu1265 import Directory,json,Path,sys
from menu_nes_live1264 import expand
from nes_test_candidates import screen
from test_nes_runtime1246 import ROM
import zlib

class Rollback(Exception):pass

class FailedClose(Directory):
    def command(self,*args):
        super().command(*args)
        if self.commands==[(18,33),(12,0),(18,66),(12,0)]:
            self.cmd^=2
    def trap(self,u,pc,size,arg):
        if pc==0x8021394:
            raise Rollback
        super().trap(u,pc,size,arg)

def reject(src,ui):
    a=FailedClose(src)
    a.release()
    a.dispatch((ui/"10.req").read_bytes())
    try:a.dispatch((ui/"1.req").read_bytes())
    except Rollback:return dict(commands=a.commands,pc="0x8021394")
    raise AssertionError("accepted corrupted CMD12")

def browse(root,lead,candidate):
    src=profile(root/"final",lead)
    ui=root/f"ui{lead}"
    for name in ("arm.ram","menu.bin","reads.json","irq.json","arm.json","observer.json"):
        assert (src/name).read_bytes()==(profile(root/"full",lead)/name).read_bytes()
    tick=read(src/"tick.json")
    assert tick["offset"]==read(src/"arm.json")["offset"]
    assert (tick["elapsed"]+tick["next_tick"]-tick["offset"])%840000==0
    selection=read(ui/"selection.json")
    assert selection["profile"]==read(root/"menu13/selection.json")["profile"]
    assert selection["profile"]["nes_board_id"]==0x95 and selection["checks"]==512
    assert (ui/"menu.sfc").read_bytes()==(src/"menu.bin").read_bytes()*2==lab.MENU*2
    for cmd in (10,1):
        assert (ui/f"{cmd}.req").read_bytes()==(root/"menu13"/f"{cmd}.req").read_bytes()
        response=(ui/f"{cmd}.out").read_bytes()
        assert len(response)==517 and int.from_bytes(response[-4:],"little")==selection["delay"][cmd==1]
    page=(ui/"10.out").read_bytes()
    assert page[0]==85 and page[257:].startswith(b"  384kSELECTED.NES\0 <dir>SD2SNES/\0")
    trace=[r.split(",") for r in (ui/"trace.csv").read_text().splitlines()]
    assert [(int(v),int(f)) for k,v,f,_ in trace if k=="request"]==[(10,7),(1,67)]
    assert [v for k,v,*_ in trace if k=="brightness"]==["15","15"]
    assert {int(v) for k,v,*_ in trace if k=="joy"}=={0,4,128}
    assert any(k=="selected" and int(v)>=12 for k,v,*_ in trace)
    screens={}
    for n,y in ((38,132),(60,150)):
        data=(ui/f"{n}.rgb").read_bytes()
        assert len(data)==512*478*3
        def pixel(x,y):
            i=(512*y+x)*3
            return data[i:i+3]
        # The highlight moves from the directory row to the file. Verify
        # the filename's complete white glyph mask survives that change.
        assert pixel(130,y)[2]==255 and pixel(130,282-y)[2]<20
        mask=bytes(pixel(x,r)==b"\xff\xff\xff" for r in range(146,158) for x in range(16,112))
        if n==38:
            assert sum(mask)>300
            glyph=mask
        else:assert mask==glyph
        screens[n]=digest(data)
    config=read(root/f"verified{lead}.json")
    assert config["selected"]==selection["profile"] and config["crc32"]==hex(zlib.crc32(ROM))
    assert config["rbf"]==digest(candidate) and config["programmed"]==8*len(candidate)
    assert config["extra"]==3 and config["irq"]>0
    return dict(tick=tick,menu=selection,display=screens,glyph=digest(glyph),
                program=config,failed_close=reject(src,ui))

def report(root):
    hw=board(BASE[1262]/"fit01")
    prior=read(Path("analysis/nes-window1262.json"))
    assert hw==prior["board"] and bus(BASE[1262]/"bus01")==prior["bus"]
    flash=read(Path("analysis/nes-window1258.json"))["flash"]
    assert digest((ELF.parent/"firmware.stm").read_bytes())==flash["sha"] and flash["free"]>=0
    ref=read(Path("analysis/nes-window1264.json"))
    assert digest(ELF.read_bytes())==ref["elf"]
    folder=root/"verified"
    sof=(folder/"board.sof").read_bytes()
    assert sof==(BASE[1262]/"fit01/output_files/board.sof").read_bytes()
    bi3=(folder/"nes-m4b.bi3").read_bytes()
    data=expand(bi3)
    assert data==(folder/"board.rbf").read_bytes()
    live=root/"full"
    lag=[read(live/f"{n}/cost.json")["lag"] for n in (210000,630000)]
    assert read(live/"first02/cost.json")["lag"]==list(map(max,zip(*lag)))
    phases={}
    for lead in (6,24):
        item=phase(live,lead,hw,paired=root/"final")
        old=ref["phases"][str(lead)]
        assert item["direct"]["pressure1252"]["release"]<=35102 and item["direct"]["max_line"]<=246
        assert item["direct"]["last_ack"]==old["direct"]["last_ack"]
        for row,base in zip(item["recovery"],old["recovery"],strict=True):
            assert row["hold"]==base["hold"]
            row["delta1264"]=row["after"]["ack973"]-base["after"]["ack973"]
            # Preserve the 1261 gain with matched input, and report 1264 drift separately.
            assert row["gain"]>0 and row["after"]["fields"]==base["after"]["fields"]
            print(lead,row["hold"],row["after"]["ack973"],row["delta1264"],row["gain"])
        item["reselect"]=browse(root,lead,data)
        phases[lead]=item
    assert phases[6]["reselect"]["display"]==phases[24]["reselect"]["display"]
    speed=screen({str(k):(68,v["direct"]["intervals"]) for k,v in phases.items()})
    assert speed["test_candidate"]
    result=dict(scope="Recorded recovery and separate 69-frame replay. Linked ARM at function and main case boundaries, CPI3. SRAM snapshot and mocked SDHC, reset, SPI, done and log writes. Default CFG. Mesen menu with pad input and ARM directory replies. Reselection to CRC and board serial stream, not the next physical game frame. Prior 1252 input pressure and 1262 RTL/fit.",
                elf=ref["elf"],flash=flash,board=hw,sof=digest(sof),bi3=digest(bi3),speed=speed,phases=phases)
    Path("analysis/nes-window1265.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
