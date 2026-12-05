"""Exercise both final ARM profiles with the user's raw 128 KiB PRG files."""
import json, struct, zlib
from pathlib import Path
from check_ff3_sd1043 import Machine, fat16
from check_cart_state1059 import state
from check_nes_retail_return1054 import run
from prepare_compat1069 import OUT
from probe_mixed1067 import CASES


def check(root=OUT, edition=1069):
    result={}
    for mode in ("debug","release"):
        src=root/mode/"link/src"
        fw=(src/"obj-nes-100/firmware.stm").read_bytes()
        size,crc,inv=struct.unpack_from("<3I",fw,8)
        assert len(fw)==size+512<=212992 and crc==zlib.crc32(fw[512:])==(inv^0xffffffff)
        from check_ff12_slot1066 import boot,install,load
        from replay_metal_slot1069 import SLOT,payload
        disk=fat16()
        def metal_machine():
            machine=boot(root,mode,disk,CASES[192][0])
            machine.rom(CASES[192][1])
            machine.u.mem_write(machine.sym["nes_board_id"],bytes([0x88]))
            machine.u.mem_write(machine.sym["nes_cart_bytes"],struct.pack("<I",786432))
            machine.state=bytearray(17168)
            machine.battery=bytearray(8192)
            return machine
        data=payload()
        install(metal_machine(),(Path.home()/"Downloads"/SLOT).read_bytes(),SLOT)
        machine=metal_machine()
        assert load(machine,0) and machine.state==data
        for kind in ("progress","frame","game-last","stop"):
            assert (f"nes-{kind}-debug{edition}".encode() in fw)==(mode=="debug")
        result[mode]={"flash":len(fw),"metal_slot_bytes":len(data)}
        machine=Machine(src,fat16())
        for mapper,board,filename in ((4,0x89,"nes-tf.bi3"),(1,0x8a,"nes-tb.bi3")):
            title,expected=CASES[mapper]
            raw=(Path.home()/"Downloads/test"/title).read_bytes()
            assert zlib.crc32(raw)==expected
            for header,length,value in ((raw[:16],len(raw),board),(raw[:16],len(raw)-1,0),
                                        (raw[:6]+bytes([raw[6]^4])+raw[7:16],len(raw),0)):
                machine.u.mem_write(0x0807fc00,header)
                assert machine.call("nes_image_id",0x0807fc00,length)==value
            game={"header_cases":3}
            if mapper==1:
                game["restored"]=state(board,expected,len(raw)-16,21264,root=root,mode=mode)
            if mode=="release":
                game["load"]=run(board,root,1,raw=raw,image="/sd2snes/"+filename,expected_prg_bytes=131072)
                assert game["load"]["menu_released"] and game["load"]["stage_blocks"]==(len(raw)-16)//512
            result[mode][mapper]=game
    (root/"arm.json").write_text(json.dumps(result,indent=2))


if __name__=="__main__":check()
