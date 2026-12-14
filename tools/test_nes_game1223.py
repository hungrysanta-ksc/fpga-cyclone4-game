# SPDX-License-Identifier: MIT
"""Resume the game idle loop at Mesen frame 969 and let RTL run the NMI."""
from pathlib import Path
import sys,shutil,tempfile
import test_nes_live1222 as base
from test_nes_live1222 import TB,hw,VHDL,SV,physical,sha,ROM_SHA


def bootstrap(wd,state,game):
    s=dict(line.split(maxsplit=1) for line in (state/"state.txt").read_text().splitlines() if " " in line)
    def val(k):return int(s[k])
    assert val("cpu.pc") in (0x96ec,0x96ed,0x96ee) and val("ppu.scanline")==240
    assert val("mapper.prgMode")==1 and val("mapper.chrMode")==0
    for name in ("cpu","wram"):
        shutil.copy(state/(name+".hex"),wd)
    def data(name):return bytes.fromhex((state/(name+".hex")).read_text())
    nt=data("nt")
    assert nt[:1024]==nt[1024:2048] and nt[2048:3072]==nt[3072:]
    (wd/"nt.hex").write_text((nt[:1024]+nt[2048:3072]).hex("\n"))
    raw=game.read_bytes()[16:]
    prg=bytearray(raw[:262144])
    (wd/"original.hex").write_text(prg.hex("\n"))
    (wd/"chr.hex").write_text(raw[262144:].hex("\n"))
    code=bytearray.fromhex("78 d8 a2 fd 9a")
    def store(addr,v): code.extend((0xa9,v,0x8d,addr&255,addr>>8))
    for i in range(8):
        store(0x8000,0x40+i)
        store(0x8001,val("mapper.registers"+str(i)))
    store(0xa000,1)
    store(0xa001,128)
    store(0xc000,val("mapper.irqReloadValue"))
    store(0xc001,0)
    store(0xe000,0)
    store(0x4017,val("io16407"))
    store(0x2003,0)
    code.extend(bytes.fromhex("a2 00 bd 00 f2 8d 04 20 e8 d0 f7"))
    store(0x2006,0x3f)
    store(0x2006,0)
    for v in data("pal"):store(0x2007,v)
    store(0x2006,0)
    store(0x2006,0)
    # DMC can restart only on a 64-byte sample boundary. Account for
    # the six preceding bytes by starting during the previous scan.
    code.extend(bytes.fromhex("a0 10 a2 00 ca d0 fd 88 d0 f8"))
    code.extend(bytes.fromhex("a2 40 ca d0 fd"))
    store(0x4010,val("io16400"))
    store(0x4012,(val("apu.dmc.currentAddr")-0xc000)//64)
    store(0x4013,val("apu.dmc.bytesRemaining")//16)
    store(0x4015,31)
    store(0x2000,0xa8)
    code.extend((0xa2,val("cpu.x"),0xa0,val("cpu.y"),0xa9,val("cpu.a"),0x58,0x4c,0xec,0x96))
    assert len(code)<512
    prg[-4096:-4096+len(code)]=code
    prg[-3584:-3328]=data("oam")
    prg[-4:-2]=bytes((0,0xf0))
    (wd/"prg.hex").write_text(prg.hex("\n"))


def warm(wd):
    # Reconstruct only previous ACKs. Never preload any data from 970.
    from test_nes_local1220 import collect,P
    frames,_=collect(P/"nes-window1219/timed01")
    entries=[0]*384
    sizes=[1,0]
    for g in range(905,970):
        for _,k,slot,tag,mask in frames[g][0][1:]:
            addr=k*256+slot
            key=mask<<13|tag
            sizes[k]=max(sizes[k],slot+1)
            if entries[addr]&0x1fffff!=key:
                entries[addr]=key
            entries[addr]|=1<<(22+(g&1))
    assert sizes==[147,128]
    (wd/"slots.hex").write_text("".join(f"{x:06x}\n" for x in entries))
    # History addresses interleave left and right half-rows. SNES VRAM
    # pages in the independent oracle store those halves 2 KiB apart.
    history=bytes(frames[g][1][(row<<6)|((x&64)<<5)|(x&63)]
                  for g in (968,969) for row in range(32) for x in range(128))
    (wd/"map.hex").write_text(history.hex("\n"))


def bench(b):
    s=base.bench(b)
    s=s[:s.index(" integer i,len,n,keyno,seq;")]+(TB/"play1223.svh").read_text()
    new=(TB/"game1223.svh").read_text()
    signals="color emphasis native_bg_high native_obj_high native_extra_sprites tap_attribute native_obj_attribute native_obj_x native_chr_logical native_scroll_v native_scroll_t native_fine_x native_pattern_mode native_palette native_scroll_access"
    s=s.replace(" nes_probe console(",new+"\n nes_probe console("+",".join("."+p+"("+p+")" for p in signals.split())+",")
    s=s.replace(".ref_wait(hold),.ref_live(live && !ack),.ref_gen(gen),.ref_word({tick>=seal,avail,q})",
        ".ref_wait(ref_wait),.ref_live(ref_live),.ref_gen(ref_gen),.ref_word(ref_word)")
    s=s.replace(".cap_start(go && live),.cap_seal(sealed_now),.cap_sample(sample && live && !sealed_now)",
        ".cap_start(begin_frame),.cap_seal(owned && valid),.cap_sample(sample && active)")
    s=s.replace("sample && live && !sealed_now","sample && active")
    s=s[:s.index(" always @(posedge clk)if(req")]+s[s.index(" wire mem_request"):]
    s=s[:s.index("   if(dut.pv && dut.tile_plan_ready)begin\n     if(issued")]+s[s.index("   if(dut.source.shared_req && dut.source.shared_ready)begin\n     if(first"):]
    s=s.replace(".cap_sample(sample && active)",".cap_sample(sample && active && !omit)")
    return s.replace(".joypad1_data(5'd0)",".joypad1_data({4'd0,pad[0]})")


def run(out,questa,b,game):
    assert sha(game)==ROM_SHA
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="live1223-") as tmp:
        wd=Path(tmp)
        def sim(tool,args,label):
            return hw.run_process(questa/(tool+".exe"),args,wd,out/(label+".log"),600)
        bootstrap(wd,out.parent/"state02",game)
        warm(wd)
        physical(wd,b)
        extra="nes_split1204 nes_stream1206 nes_window1207 nes_port1207 nes_side1210 nes_obj1209 nes_rows1208 nes_queue_ram1208 nes_native_frame201 nes_native_planes165 nes_patch_capture181 nes_patch_rows181 nes_native_compact181 nes_native_raster181 nes_history1211"
        names=SV+["cart_nrom.sv","nes_probe.sv","nes_checkpoint_memory.sv",
            "nes_local_memory.sv","nes_native_ciram165.sv"]+[name+".sv" for name in
            (*hw.MODULES[:4],"nes_domain_reset124","nes_direct206","nes_rom_service",*extra.split())]
        for name in VHDL+names:
            (wd/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copy(b/name,wd/name)
        # Same declaration ordering as test_nes_window1207 for Questa.
        raster=wd/"nes_native_raster181.sv"
        line=" assign column1187={line_v[10],line_v[4:0]};"
        raster.write_text(raster.read_text().replace(line,"").replace(" wire line_start=",line+"\n wire line_start="))
        shutil.copy(TB/"defer1222_tb.sv",wd)
        (wd/"live.sv").write_text(bench(b))
        sim("vlib",["work"],"lib")
        for i,name in enumerate(VHDL):sim("vcom",["-2008",name],"vhdl"+str(i))
        sim("vlog",["-sv","-mfcu","+define+LIVE1166",*names,"live.sv","defer1222_tb.sv"],"compile")
        check=sim("vsim",["-c","defer1222_tb","-do","run -all; quit -f"],"abort")
        assert "PASS1222 abort=7 restart=7" in check
        for lead,ps in ((6,3500),(24,0)):
            try:
                log=sim("vsim",["-c","-L","altera_mf_ver","local1220_tb",f"-gPHASE_PS={ps}","-do","run -all; quit -f"],f"game-{lead}")
                assert "PASS1223 game" in log
            finally:
                if (wd/"game.txt").exists():shutil.copy(wd/"game.txt",out/f"game-{lead}.txt")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
