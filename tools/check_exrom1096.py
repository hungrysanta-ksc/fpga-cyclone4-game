"""End-to-end ARM image checks with emulated FAT, SPI, checkpoint and menu ports."""
import json, struct, zlib, hashlib
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB
from unicorn.arm_const import UC_ARM_REG_PC
from prepare_exrom1096 import ROOT,OUT,CAP
from probe_exrom1086 import games
from check_cart_state1059 import state
import check_cart1090 as c
import check_exrom1095 as last

def startup(src):
    fw=(src/"firmware.stm").read_bytes()
    size,crc,inv=struct.unpack_from("<III",fw,8)
    assert fw[:4]==b"STM3" and len(fw)==size+512<=212992 and zlib.crc32(fw[512:])==crc==(inv^0xffffffff)
    with (src/"sd2snes.elf").open("rb") as f:
        elf=ELFFile(f)
        sym={s.name:s["st_value"] for s in elf.get_section_by_name(".symtab").iter_symbols()}
        data=elf.get_section_by_name(".data").data()
        assert elf.get_section_by_name(".bss")["sh_type"]=="SHT_NOBITS"
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    u.mem_map(0x08000000,0x40000)
    u.mem_map(0x20000000,0x10000)
    u.mem_write(0x0800c000,fw)
    u.mem_write(0x20000000,b"\xa5"*65536)
    stop=sym["main"]&~1
    u.emu_start(sym["_start"]|1,stop,count=100000)
    assert u.reg_read(UC_ARM_REG_PC)==stop
    a,b=sym["__bss_start__"],sym["__bss_end__"]
    assert u.mem_read(sym["__data_start"],len(data))==data
    assert not any(u.mem_read(a,b-a)) and u.mem_read(b,65536-(b&65535))==b"\xa5"*(sym["__stack"]-b)
    assert all(a<=sym[k] and sym[k]+n<=b for k,n in (("ptrcache",8192),("pcm_cltbl",400),("msu_cltbl",400)))
    return dict(flash=len(fw),free=212992-len(fw),sha256=hashlib.sha256(fw).hexdigest(),data=len(data),bss=b-a)

def audit(mode):
    src=OUT/mode/"link/src"
    result=startup(src/"obj-nes-100")
    print(mode,result,flush=True)
    new=c.Machine(src,c.fat16())
    old=c.Machine(last.OUT/mode/"link/src",c.fat16())
    count=0
    for f in c.FOLDER.glob("*.nes"):
        data=f.read_bytes()
        before=c.classify(old,data[:16],len(data))
        after=c.classify(new,data[:16],len(data))
        if after!=before:
            assert not before and after==0x90 and f in games().values(),f
        else:count+=1
    result["unchanged"]=count
    last.ref.OUT=last.OUT
    for game,file in games().items():
        data=file.read_bytes()
        n=len(data)-16
        if game=="jump2":
            assert not c.classify(new,data[:16],len(data))
            continue
        assert c.classify(new,data[:16],len(data))==0x90
        for i,mask in ((6,4),(8,16),(10,1),(11,1)):
            h=bytearray(data[:16]);h[i]^=mask
            assert not c.classify(new,h,len(data))
        assert not any(c.classify(new,data[:16],len(data)+i) for i in (-1,1))
        assert (OUT/(game+".spi")).read_bytes()==(CAP/(game+".spi")).read_bytes()
        d0,frame,remaining=last.firmware(src/"obj-nes-100",game,0x90)
        assert d0==21
        crc=zlib.crc32(data)
        item=dict(crc=f"{crc:08x}",size=n,d0_sram=d0,frame=frame,remaining=remaining)
        item["state"]=state(0x90,crc,n,22280,root=OUT,mode=mode)
        if mode=="debug":
            assert c.debug_crc(data,OUT,0x90)==1
            item["verified_blocks"]=n//512
        else:
            item["menu"]=c.run(0x90,OUT,1,raw=data,image="/sd2snes/nes-ex5w.bi3",expected_prg_bytes=data[4]*16384)
        print(mode,game,item,flush=True)
        result[game]=item
    return result

if __name__=="__main__":
    assert (OUT/"loader.log").read_text(errors="replace").count("# PASS ExROM")==2
    report={mode:audit(mode) for mode in ("debug","release")}
    (OUT/"arm.json").write_text(json.dumps(report,indent=2)+"\n")
