# SPDX-License-Identifier: MIT
"""Bind the ARM schedule to the executed Lua for each recovery and the BASE boot."""
from report_nes_phase1263 import (Path,sys,read,warm,pressure,ROOT,board,bus,BASE,
                                 sample,digest)
from replay_nes_live1264 import profile,timing,W
from arm_nes_live1264 import lab,Run,ELF
from menu_nes_live1264 import install
from fat_nes_rejoin1249 import volume
from collections import Counter
import re,json,zlib

class Damaged(Run):
    def command(self,*args):
        super().command(*args)
        if self.sectors[-1][1]==66:self.bits[100]^=1
    def restore_menu(self):
        raise RuntimeError("unexpected success")
    def invoke(self,name,*args):
        result=super().invoke(name,*args)
        if name=="native_frames222":
            assert self.i==0 and not self.acks and not self.mail and b"SD CRC mismatch" in self.uart
            assert self.invoke("nes_diag_sd_failed")==1
            raise Rejected
        return result

class Rejected(Exception):pass

def negative(offset):
    lab.STACK=0x2000fd00
    a=Damaged(offset)
    a.base_reply=lab.response
    lab.response=a.reply
    try:a.exercise()
    except Rejected:return dict(sector=a.sectors[-1][1],e1=a.i)
    finally:lab.response=a.base_reply
    raise AssertionError("bad SD data not rejected")

def lag(script):
    return list(map(int,re.search(r"local lag=\{([^}]+)\}",script)[1].split(",")))

def phase(root,lead,hw,*,paired=None):
    src=profile(root/"full" if paired is None else paired,lead)
    arm=read(src/"arm.json")
    assert arm["receipts"]==198 and arm["mail"]==["7a00ff","7a07f801fe"] and not arm["warning"]
    assert arm["menu_crc32"]==hex(zlib.crc32(lab.MENU))=="0xc014b571"
    assert arm["margin"]>0 and arm["service"]>0 and arm["pin_insns"]==0
    assert arm["sector_calls"]=={"0":778,"50":10,"100":32,"149":10,"199":597}
    assert arm["samples"]==1427*1040
    expected=install(volume())
    assert arm["menu"]==["nes_menu_classify076","nes_return_copy_menu",
        dict(base_sectors=333,base_bytes=len(expected),sha256=digest(expected),token=165,
             menu_sectors=264,write=65536,read=65536)]
    irq=read(src/"irq.json")
    assert len(irq)==arm["irq"] and sum(bool(x[-1]) for x in irq)==arm["irq_in_payload"]>0
    arm["by_stage"]=dict(Counter(x[0] for x in irq))
    assert all(0<=x[4]<840000 for x in irq)
    arm["irq_max_lateness_cycles"]=max(x[4] for x in irq)
    arm["irq_during_run_sd"]=sum(bool(x[-1]) and x[1]<199 for x in irq)
    assert arm["irq_during_run_sd"]>0 and arm["margin"]>=1024
    # Profile with BASE programming must match the earlier pre-BASE capture exactly.
    for filename in ("reads","irq","observer"):
        def pre(d):return [r for r in read(d/f"{filename}.json") if r[int(filename=="irq")]<199]
        assert pre(src)==pre(profile(root,lead))
    schedule={}
    for g in (970,972):
        code=(W/f"cpu07/{g}/legacy.lua").read_text()
        schedule[g]=lag(timing(src,lead,g,code))
        for f in ("cycles.json","receipts.bin","arrivals.tsv"):
            rel=f"fast/{g}/{f}"
            assert (src/rel).read_bytes()==(profile(root,lead)/rel).read_bytes()
    cases=[]
    for hold in (0,12):
        pair=[]
        for v,key in ((1261,"old"),(1262,"sha256")):
            d=root/f"{v}-{lead}-0-{hold}"
            for g in (970,972):
                assert lag((d/str(g)/"legacy.lua").read_text())==schedule[g]
                for f in ("receipts.bin","arrivals.tsv"):
                    assert (d/str(g)/f).read_bytes()==(src/f"fast/{g}"/f).read_bytes()
            pair.append(sample(root,v,lead,0,hold,hw[key],begin=schedule[970][50]))
        old,new=pair
        assert new["pre_seal"] and new["map_dma"][-1][0]==77 and new["fields"]==[70,78,93,101]
        assert new["ack973"]<old["ack973"]
        nominal=read(Path("analysis/nes-window1263.json"))["phases"][str(lead)]["samples"]
        ref=next(x["new"] for x in nominal if x["delay"]==0 and x["hold"]==hold)
        cases.append(dict(hold=hold,before=old,after=new,gain=old["ack973"]-new["ack973"],
                          delta1263=new["ack973"]-ref["ack973"]))
    cuts=read(root/f"cuts-{lead}.json")
    assert set(cuts)=={"0","1","7","8"} and all(0<t<4096 for t in cuts.values())
    direct=warm(lead,root/"final")
    assert direct["intervals"]==68 and direct["last_ack"]==warm(lead,BASE[1262]/"final")["last_ack"]
    pc,t=map(int,(root/f"final/keys01/switch-{lead}.log").read_text().splitlines()[-1].split())
    assert pc==0xa000 and t<0
    direct["handoff_before_origin"]=-t
    direct["pressure1252"]=pressure(lead,ROOT)
    print(lead,arm["by_stage"],[(x["gain"],x["delta1263"]) for x in cases],direct["last_ack"])
    return dict(arm=arm,cuts=cuts,direct=direct,recovery=cases,sd_fault=negative(arm["offset"]),
                first_e1=schedule[970][0])

def report(root):
    hw=board(BASE[1262]/"fit01")
    prior=read(Path("analysis/nes-window1262.json"))
    assert bus(BASE[1262]/"bus01")==prior["bus"] and hw["sha256"]==prior["board"]["sha256"]
    assert digest((ELF.parent/"firmware.stm").read_bytes())==read(Path("analysis/nes-window1258.json"))["flash"]["sha"]
    profiles=[read(root/f"{n}/cost.json") for n in (210000,630000)]
    assert read(root/"first02/cost.json")["lag"]==list(map(max,zip(*(p["lag"] for p in profiles))))
    menu=root/"menu05"
    assert (menu/"menu.sfc").read_bytes()==lab.MENU*2
    boot=[x.split(",") for x in (menu/"menu.csv").read_text().splitlines()]
    assert boot[0][0]=="reset" and boot[0][-1]=="ff02" and boot[-1][0]=="visible"
    assert [int(x[1]) for x in boot if x[0]=="screen"][-15:]==list(range(1,16))
    assert any(x[:2]==["cmd","27"] for x in boot)
    result=dict(scope="Linked SDHC CMD17, timer and BASE menu. Emulated pins, no directory service. Mesen schedules from ARM traces, separate 69 frames. 84 MHz / CPI 3 model. Stored 1252 pressure and 1262 RTL replay. No physical timing.",
                rom=hw["sha256"],elf=digest(ELF.read_bytes()),menu_reset=boot[0],menu_enabled=boot[-1],
                phases={lead:phase(root,lead,hw) for lead in (6,24)})
    Path("analysis/nes-window1264.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))
