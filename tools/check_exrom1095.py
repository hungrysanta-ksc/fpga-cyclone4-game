"""CPU IRQ timing, legacy/wide receiver equivalence and full link sizes."""
import binascii, json, re, shutil
from arm_exrom1095 import ROOT,PREV,OUT,FILES
from prepare_exrom1086 import cartridge
import check_exrom1094 as ref
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_PC


def firmware(src,game,board=0x8c):
    # Run the code from the full binary. Supply the SPI transfers from the
    # RTL fixture, SRAM init as at startup and a non-advancing timer.
    with (src/"sd2snes.elf").open("rb") as f:
        elf=ELFFile(f)
        sym={s.name:s["st_value"] for s in elf.get_section_by_name(".symtab").iter_symbols()}
        data=elf.get_section_by_name(".data")
        ram=data["sh_addr"],data.data()
        # Runtime keeps the receiver on the stack. ptrcache in .ahbram
        # belongs to telemetry and is written by block1029/input900.
        stack_log=(src/"nes_h1_stm32.su").read_text()
        run=int(re.search(r"native_frames222\S*\s+(\d+)\s+static",stack_log)[1])
        frame=sym["__stack"]-run
        assert frame>sym["__bss_end__"]+1024
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    u.mem_map(0x08000000,0x40000)
    u.mem_map(0x20000000,0x10000)
    u.mem_map(0xe0000000,0x10000)
    u.mem_write(0x0800c000,(src/"sd2snes.bin").read_bytes())
    u.mem_write(*ram)
    u.mem_write(sym["nes_board_id"],bytes([board]))
    u.mem_write(sym["nes_cart_bytes"],(0x180000 if game=="danpei2" else 0x200000).to_bytes(4,"little"))
    blocks,_,trace=ref.read_spi(game)
    want=ref.Machine()
    want.u.mem_write(want.sym["trace"],trace)
    assert want.step(6,0,len(trace))==0
    at=0
    d0=0
    def transfer(u,pc,size,ctx):
        nonlocal at,d0
        tx,rx,n=[u.reg_read(UC_ARM_REG_R0+i) for i in range(1,4)]
        assert n==int.from_bytes(trace[at:at+2],"little") and n>0
        at+=2
        assert bytes(u.mem_read(tx,n))==trace[at:at+n]
        if trace[at]==0xd0:
            assert 0x20000000<=tx<0x20020000
            d0+=1
        at+=n
        u.mem_write(rx,trace[at:at+n])
        at+=n
        u.reg_write(UC_ARM_REG_R0,1)
    u.mem_write(0x08001000,b"\x70\x47")
    u.hook_add(UC_HOOK_CODE,transfer,begin=0x08001000,end=0x08001000)
    def call(name,*args):
        for i,v in enumerate((frame,*args)):u.reg_write(UC_ARM_REG_R0+i,v)
        u.reg_write(UC_ARM_REG_SP,frame)
        u.reg_write(UC_ARM_REG_LR,0x08002001)
        u.emu_start(sym["nes_native165_"+name]|1,0x08002000,count=2000000)
        assert u.reg_read(UC_ARM_REG_PC)==0x08002000
        return u.reg_read(UC_ARM_REG_R0)
    call("reset")
    for i in range(len(blocks)):
        assert call("poll",0x08001001,0)==1,(game,i,at)
        if i==len(blocks)-2:assert call("prepare",1,0x08001001,0)==1
    assert at==len(trace) and d0>0
    assert u.mem_read(frame,want.size)==want.u.mem_read(want.sym["frame"],want.size)
    return d0,run,frame-sym["__bss_end__"]


def irq(game):
    results=[]
    for tag in ("base","hold"):
        assert (OUT/f"{tag}.sv").read_text()==cartridge(tag=="hold")
        text=(OUT/f"{tag}-{game}.log").read_text(errors="replace")
        assert "# PASS " in text and "# Errors: 0," in text
        line,dot,rise=map(int,re.search(r"IRQ line=\s*(\d+) dot=\s*(\d+) tick=(\d+)",text).groups())
        at=int(re.search(r"CART status=c0 tick=(\d+)",text)[1])
        byte,t,vec=re.search(r"CPU status=(\w+) tick=(\d+) vector=(\w+)",text).groups()
        assert int(t)==at+2 and byte==("40" if tag=="base" else "c0")
        results.append([line,dot,rise,at,int(t),vec])
    assert results[0]==results[1]
    return dict(zip(("line","dot","irq_tick","cart_tick","cpu_tick","vector"),results[1]),
                old="40",fixed="c0",matched_writes=int(re.search(r"writes=(\d+)",text)[1]))


def legacy_packets(game,codec,version,gen):
    records=[int(l,16) for l in (PREV/(game+".records")).read_text().splitlines()]
    # Same geometry, target an ordinary 14-bit board. Include a complete page
    # in scrambled order and one exceptional row, independent of game content.
    header=(records[0]-(2<<48)) | (version<<48)
    yield b"\xe0\x00"+gen.to_bytes(2,"big")+(header&((1<<64)-1)).to_bytes(8,"big")
    words=[((i%63)+8192)|((i&3)<<14) for i in range(924)]
    def u16(n):return n.to_bytes(2,"big")
    if codec=="packed":
        for start in range(0,len(words),4):
            yield u16(4096+start)+u16(gen)+b"".join(map(u16,words[start:start+4]))
    elif codec in ("crc","copy"):
        for start in range(0,len(words),99):
            part=words[start:start+99]
            if codec=="copy":
                # Literal row followed by two copies at distance 33.
                row=b"".join(x.to_bytes(2,"little") for x in part[:33])
                raw=row*(len(part)//33)
                encoded=b"\x20"+row+b"\xff\xe0"*(len(part)//33-1)
            else:
                raw=b"".join(x.to_bytes(2,"little") for x in part)
                encoded=bytes([len(part)-1])+raw
            yield b"\xff\xff"+u16(gen)+u16(start)+u16(len(part))+u16(binascii.crc_hqx(raw,65535))+encoded
    else:
        for start in range(0,len(words),33):
            yield u16(0xd020)+u16(gen)+u16(words[start])
    tail=[]
    for v in records[309:]:
        if v>>93==2:
            index=(v>>64)&8191
            v=(v&~((7<<49)|8191)) | (0x340+(index^3))
        if v>>93==3:v=(v&~(65535<<19))|(0x3ffe<<19)
        tail.append(v)
    yield from ref.packets(tail,gen)


def legacy():
    ref.OUT=OUT/"legacy"
    old=ref.Machine()
    ref.OUT=OUT
    new=ref.Machine()
    count=pages=commands=0
    for game in ref.GAMES:
        for codec in ("packed","crc","repeat","copy"):
            for board,version in [(0x8c,0),(0x84,0),(0x84,1)]:
                for m in (old,new):m.step(0,board,0x140000)
                token=0
                for gen in (1,2,3):
                    p=list(legacy_packets(game,codec,version,gen))
                    for m in (old,new):
                        err=m.receive(p,token)
                        assert err==0,(game,codec,board,version,gen,err)
                    token+=len(p)
                    left,right=old.plan(),new.plan()
                    assert left==right and old.step(4)==new.step(4)
                    assert old.step(7)==new.step(7)==(0x341 if game=="knight2" else 0)
                    pages+=bool(new.step(7))
                    assert old.step(3,0,1)==new.step(3,0,1)<400
                    count+=1
                    commands+=len(left)
    p=list(legacy_packets("knight2","crc",0,1))
    new.step(0,0x8c,0x140000)
    assert new.receive([p[0],p[1][:-1]+bytes([p[1][-1]^1])])==136
    new.step(0)
    assert new.receive(p)==102
    new.step(0,0x8c,0x140000)
    assert new.receive(ref.read_spi("knight2")[0])==102
    return dict(frames=count,plans=commands,page_hints=pages,old_frame_bytes=old.size,new_frame_bytes=new.size)


def check():
    ref.OUT=OUT
    data={}
    for game in ref.GAMES:
        for suffix in (".records","-capture.log","-spi.log",".spi"):
            shutil.copyfile(PREV/(game+suffix),OUT/(game+suffix))
        data[game]=dict(irq=irq(game),wide=ref.case(game))
        assert (OUT/(game+".plans")).read_bytes()==(PREV/(game+".plans")).read_bytes()
    data["legacy"]=legacy()
    for mode in ["debug","release"]:
        src=OUT/mode/"link/src"
        for f in FILES+["nes_plan_service200.c"]:
            assert (src/f).read_bytes()==(OUT/f).read_bytes()
        log=(src.parent/"build1095.log").read_text()
        assert "error:" not in log and "LINK" in log
        final=src/"obj-nes-100/sd2snes.bin"
        n=final.stat().st_size
        assert n<=212992
        d0={}
        for g in ref.GAMES:
            d0[g],run,remaining=firmware(final.parent,g)
        data[mode]=dict(flash=n,free=212992-n,run_stack=run,
                        bytes_before_callers_callees_and_interrupts=remaining,sram_d0=d0)
    data["scope"]="Controlled IRQ entry, isolated Cortex-M4 comparisons and full firmware links. No new loader admission, board FIT, real boot or SD handoff."
    (ROOT/"analysis/nes-cart1095.json").write_text(json.dumps(data,indent=2)+"\n")
    print(data)


if __name__=="__main__":check()
