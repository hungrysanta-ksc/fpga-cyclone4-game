"""Check final ARM links, observed MMC5 address mappings, SD saves and package the two builds."""
import json
import re
import struct
import zipfile
import zlib
from collections import Counter
from pathlib import Path

from check_nes_pair1054 import drive
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_R1
from check_cart_state1059 import state
from check_ff3_backdrop1046 import captured, check
from check_ff3_sd1043 import Machine, fat16
from check_nes_retail_return1054 import run
from package_mixed1068 import decode, digest, passed
from prepare_compat1071 import OUT as PREVIOUS
from probe_exrom1072 import OUT, ROOT, GAMES


def reference(key):
    lines=(OUT/(key+".summary")).read_text().splitlines()
    assert lines[-1]=="END 3600"
    trace=(OUT/(key+".trace")).read_bytes()
    writes=Counter()
    values={}
    counts=Counter()
    for line in trace.splitlines():
        kind,addr,value=line.decode().split()
        counts[kind]+=1
        if kind=="0":
            writes[addr]+=1
            values.setdefault(addr,set()).add(value)
    products=next(s.split()[1:] for s in lines if s.startswith("PRODUCT "))
    return dict(product_reads_checked=list(map(int,products)),first_status={s.split()[2]:int(s.split()[1]) for s in lines if s.startswith("STATUS ")},frames=3600,crc32=f"{GAMES[key][1]:08x}",unique_sample_hashes=len({s.split()[-1] for s in lines if s.startswith("FRAME ")}),
                accesses=dict(counts),writes=dict(writes),values={a:sorted(v) for a,v in values.items()},
                reads={s.split()[1]:int(s.split()[2]) for s in lines if s.startswith("READ ")},trace_sha256=digest(trace))


def debug_crc(data, root=OUT, board=0x84, expected_crc=None, rejected_offset=None, *, reentry=True, resolved=None, image=None, initial_image=None):
    m=Machine(root/"debug/link/src",drive(data))
    m.rom(zlib.crc32(data) if expected_crc is None else expected_crc);u=m.u
    u.mem_write(m.sym["nes_board_id"],bytes([board]))
    u.mem_write(m.sym["nes_cart_bytes"],struct.pack("<I",len(data)-16))
    u.mem_write(m.sym["ff3_next_slot"],bytes([int(reentry)]))
    u.mem_write(0x0807fc00,b"0:/test.nes\0")
    u.mem_map(0x21000000,0x2000)
    u.mem_map(0x20010000,0x1000)
    u.mem_write(m.sym["__stack"],struct.pack("<III",0x21001000,0x21001001,0x21001002))
    if initial_image is not None:u.mem_write(0x0807fd00,initial_image+b"\0")
    steps=[]
    def progress(cpu,pc,size,unused):
        steps.append(cpu.reg_read(UC_ARM_REG_R1))
        cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    pc=m.sym["nes_diag_progress"]&~1
    u.hook_add(UC_HOOK_CODE,progress,None,pc,pc)
    class ReachedProgrammer(Exception):pass
    if image is not None:
        # Cold selection ends at the physical configuration boundary.
        from unicorn.arm_const import UC_ARM_REG_R0
        requested=[]
        def selected(cpu,pc,size,unused):
            assert bytes(cpu.mem_read(cpu.reg_read(UC_ARM_REG_R0),len(image)+1))==image+b'\0'
            requested.append(image)
            assert steps.pop()==0
            raise ReachedProgrammer
        pc=m.sym["nes_diag_fpga_pgm"]&~1
        u.hook_add(UC_HOOK_CODE,selected,None,pc,pc)
    try:
        result=m.call("prepare_rom893.constprop.0",0x0807fc00,0x0807fd00 if initial_image is not None else 0x0807fc00,0,0x21000000,instructions=500000000 if board==0x90 else 220000000)
    except ReachedProgrammer:
        result=requested[0]
    end=len(data)-16 if rejected_offset is None else rejected_offset
    assert steps==list(range(256,end+1,256)),len(steps)
    if image is not None:assert requested==[image]
    if resolved is not None:
        assert result and u.mem_read(m.sym['nes_board_id'],1)[0]==resolved
    if board==0xa8 and result:
        mode=4 if zlib.crc32(data) in (0xe97c51a4,0xb04ece9e) else ((data[6]&1)<<3)|(4 if data[7]>>4==3 else 0)
        assert u.mem_read(m.sym['nes_ux_config'],1)[0]==mode
    return result


def arm():
    rom=(Path.home()/"Downloads/test"/GAMES["tenchi2"][0]).read_bytes()
    dq4=next((Path.home()/"Downloads/test").glob("Dragon Quest IV*.nes")).read_bytes()
    sea=(Path.home()/"Downloads/test"/GAMES["voyage"][0]).read_bytes()
    results={}
    for mode in ("debug","release"):
        src=OUT/mode/"link/src"
        m=Machine(src,fat16())
        fw=(src/"obj-nes-100/firmware.stm").read_bytes()
        size,crc,inv=struct.unpack_from("<III",fw,8)
        assert fw[:4]==b"STM3" and len(fw)==size+512<=212992 and zlib.crc32(fw[512:])==crc==(inv^0xffffffff)
        for name in ("progress","frame","game-last","stop"):
            assert (("nes-"+name+"-debug1072").encode() in fw)==(mode=="debug")
        for data,delta,expected in ((rom,0,0x84),(dq4,0,0x84),(sea,0,0),(rom,-1,0)):
            m.u.mem_write(0x0807fc00,data[:16])
            assert m.call("nes_image_id",0x0807fc00,len(data)+delta)==expected
        assert state(0x84,GAMES["tenchi2"][1],1048576,22280,root=OUT,mode=mode)==22280
        results[mode]=dict(flash=len(fw),sha256=digest(fw),battery_bytes=8192,state_bytes=22280)
    assert debug_crc(rom)==debug_crc(dq4)==1
    assert debug_crc(rom[:-1]+bytes([rom[-1]^1]))==0
    results["debug"]["load_crc_blocks_per_image"]=4096
    for label,data,bad in (("tenchi2",rom,False),("dq4",dq4,False),("unresolved",rom[:-1]+bytes([rom[-1]^1]),True)):
        results["release"][label]=run(0x84,OUT,1,raw=data,image="/sd2snes/nes-m5.bi3",reject_crc=bad)
    return results


def package():
    result=dict(edition=1072,reference={k:reference(k) for k in GAMES},arm=arm(),archives={})
    result["pins"]=passed(OUT/"pins-vsim.log","PASS Tenchi2 MMC5 pins")
    result["resume"]=passed(OUT/"resume-5-vsim.log","PASS cartridge CPU resume")
    path=OUT/"opening/resume-5-vsim.log"
    result["opening"]=passed(path,"PASS opening capture trace")
    geometry=list(captured(path))
    assert len(geometry)>=2
    result["plans"]={mode:check(OUT/mode/"link/src",[],geometry,board=0x84,fold_backdrop=True) for mode in result["arm"]}
    prev=json.loads((ROOT/"analysis/nes-compat1071.json").read_text())
    release_board=OUT.parent/"nes-carts1059/board-5"
    debug_board=OUT.parent/"nes-dq4-movement1061/board"
    modules=["cart_nrom.sv","nes_probe.sv","nes_native_frame201.sv","nes_checkpoint_memory.sv",
             "nes_native_compact181.sv","nes_native_ciram165.sv","nes_local_memory.sv","nes_patch_capture181.sv",
             "nes_patch_rows181.sv","nes_native_raster181.sv","nes_native_planes165.sv"]
    modules.extend(re.findall(r"^set_global_assignment -name (?:VHDL|SYSTEMVERILOG)_FILE ((?:rtl|sys)/\S+)",
                              (release_board/"board.qsf").read_text(),re.M))
    assert all((release_board/n).read_bytes()==(debug_board/n).read_bytes() for n in modules)
    result["identical_simulated_modules"]=len(modules)
    for mode,prior in prev["archives"].items():
        source=PREVIOUS/prior["zip"]
        assert digest(source.read_bytes())==prior["sha256"]
        with zipfile.ZipFile(source) as archive:
            files={n:archive.read("sd2snes/"+n) for n in prior["files"]}
        assert {n:digest(v) for n,v in files.items()}==prior["files"]
        fit=OUT.parent/("nes-dq4-movement1061/fit" if mode=="debug" else "nes-carts1059/fit-5")
        routed=(fit/"board.rbf").read_bytes()
        assert decode(files["nes-m5.bi3"])==routed
        result["arm"][mode]["mmc5_rbf_sha256"]=digest(routed)
        files["firmware.stm"]=(OUT/mode/"link/src/obj-nes-100/firmware.stm").read_bytes()
        manifest=dict(edition=1072,profile=mode,files={n:digest(v) for n,v in files.items()})
        target=OUT/f"NES-1072-{mode.upper()}-SD-ROOT.zip"
        tmp=target.with_suffix(".tmp")
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as archive:
            for n,v in files.items():archive.writestr("sd2snes/"+n,v)
            archive.writestr("manifest.json",json.dumps(manifest,indent=2))
            archive.write(ROOT/"docs/nes-exrom1072.ko.md","README-KO.txt")
        with zipfile.ZipFile(tmp) as archive:
            assert archive.testzip() is None and all(digest(archive.read("sd2snes/"+n))==h for n,h in manifest["files"].items())
        tmp.replace(target)
        result["archives"][mode]=dict(zip=target.name,sha256=digest(target.read_bytes()),**manifest)
    (ROOT/"analysis/nes-exrom1072.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":
    package()
