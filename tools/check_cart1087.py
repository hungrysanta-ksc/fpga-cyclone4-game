"""Reproduce the pre-restore failure and run the supplied slots through real FatFs."""
import json
import re
import struct
from check_ff12_slot1066 import (RAM, ROOT_DIR, FIL, BUF, boot, fat16, load, mount_file)
from check_vrc6_stop1080_arm import exercise
from check_nes_retail_return1054 import run
from check_surom1085 import FOLDER
from replay_cart1087 import verified, save_file
from prepare_cart1087 import CARTS, OUT, PREVIOUS
from package_mixed1068 import passed


def check(m, target=OUT, extra_check=None):
    board,_,stem,crc=CARTS[m]
    disk=fat16()

    def mounted(mode):
        machine=boot(target,mode,disk[:],stem+".nes")
        machine.rom(crc)
        machine.u.mem_write(machine.sym["nes_board_id"],bytes([board]))
        machine.u.mem_write(machine.sym["nes_cart_bytes"],struct.pack("<I",0x60000))
        machine.battery=bytearray(8192)
        machine.state=bytearray(21264)
        return machine

    writer=mounted("release")
    writer.u.mem_write(writer.sym["ff3_writing_save"],b"\1")
    for folder in ("/sd2snes","/sd2snes/nesstate"):
        writer.u.mem_write(RAM,folder.encode()+b"\0")
        assert writer.call("f_mkdir",RAM)==0
    files={}
    for slot in ((0,1) if m==10 else (1,)):
        data=verified(m,slot)
        assert mount_file(writer,ROOT_DIR+save_file(m,slot).name,10)==0
        writer.u.mem_write(BUF,data)
        assert writer.call("f_write",FIL,BUF,len(data),RAM+256)==0
        assert int.from_bytes(writer.u.mem_read(RAM+256,4),"little")==len(data)
        assert writer.call("f_close",FIL)==0
        files[slot]=data[36:]
    disk=writer.disk
    result={}
    for version,root in ((1086,PREVIOUS),(1087,target)):
        path=OUT/f"cart{version}_{m}-cart{version}.log"
        passed(path,f"PASS {version} ")
        responses=re.findall(r"^# SLOT reply=([0-9a-fA-F]{12})",path.read_text(errors="replace"),re.M)
        assert len(set(responses))==1 and len(responses)==version-1085
        status=bytes.fromhex(responses[0])
        assert status[0]==board
        result[version]={"status":responses[0]}
        for mode in ("release","debug"):
            result[version][mode]=exercise(mode,version==1087,root,board=board,crc=crc,status=status)
        if version==1087:
            result["retail"]=run(board,root,1,raw=(FOLDER/(stem+".nes")).read_bytes(),
                                 image=f"/sd2snes/nes-{CARTS[m][1]}.bi3",
                                 slot_replies=[bytes.fromhex(s) for s in responses])
    for mode in ("release","debug"):
        for slot,payload in files.items():
            machine=mounted(mode)
            if slot:
                assert load(machine,0) and bytes(machine.state)==payload
                if extra_check:
                    extra_check(mounted(mode),mode,payload)
            else:
                assert machine.call("nes_restore_boot_battery") and bytes(machine.battery)==payload
            assert machine.flags==0 and machine.writes==0
            print(mode,m,slot,len(payload),"bytes matched after resume",flush=True)
    result["slot_bytes"]={slot:len(data) for slot,data in files.items()}
    return result


if __name__=="__main__":
    report={m:check(m) for m in CARTS}
    (OUT/"slots.json").write_text(json.dumps(report,indent=2)+"\n")
