# SPDX-License-Identifier: MIT
"""Exercise linked MS rates, selection, menu return and slot interoperability."""
import json,sys
from prepare_fps1461 import OUT,ARM,PREV
from play_boards1334 import GAMES,CARTS,LEGACY
from nes_library1458 import rom
from run_nes_joint1277 import probe
from check_boards1312 import select,debug_first_data
from check_surom1085 import run,state,debug_crc

IMAGE='/sd2snes/nes-ms.bi3'
PRIOR=PREV/'trial'

def speed():
    sizes={0xd0:8,0xd1:255,0xd2:8,0xd3:8,0xe0:20,0xe1:259,0xe8:20,0xe9:105,0xea:7,0xeb:7,0x70:8,0x73:8}
    results={}
    for mode in ('debug','release'):
        for root,fast in [(PRIOR,False),(ARM,True)]:
            for board in (0x85,0x8f,0x86,0xa4):
                rates=[]
                for op,n in sizes.items():
                    quick=(board==0xa4 or (board in (0x85,0x8f) and fast)) and op not in (0xeb,0x70,0x73)
                    hz=probe(root/mode/'link/src/obj-nes-100/sd2snes.elf',op,n,board)[-1]
                    assert hz==(5250000 if quick else 2625000),(mode,board,op,hz)
                    rates.append(hz)
                results[f'{mode}-{root.parent.name}-{board:02x}']=rates
        print('rates',mode,flush=True)
    (OUT/'speeds.json').write_text(json.dumps(dict(commands=list(sizes),hz=results)))

def game(key):
    name,crc=GAMES[key]
    chip=CARTS[name][0]
    raw=rom(crc).read_bytes()
    for mode in ('debug','release'):
        if key in LEGACY:select(ARM,mode,raw,0x86,'/sd2snes/nes-sxu.bi3')
        else:select(ARM,mode,raw,chip,IMAGE)
    if key in LEGACY:
        assert debug_crc(raw,ARM,0x86,reentry=False,initial_image=b'/sd2snes/nes-sxu.bi3',
                         resolved=chip,image=IMAGE.encode())==IMAGE.encode()
    assert debug_first_data(ARM,raw,chip,IMAGE)[-1]==0x61
    retail=run(chip,ARM,1,raw=raw,image=IMAGE)
    assert retail['menu_released']
    result=dict(id=chip,menu=True,legacy=key in LEGACY)
    if key in ('cocoron','zelda'):
        for mode in ('debug','release'):
            for src,dst in ((PRIOR,ARM),(ARM,PRIOR)):
                assert state(chip,crc,len(raw)-16,21264,root=src,restore_root=dst,
                             mode=mode,has_battery=True,check_lengths=True)==21264
        result.update(synthetic_slot_bytes=21264,bidirectional=True)
    print('PASS',key,flush=True)
    (OUT/(key+'.json')).write_text(json.dumps(result))

if __name__=='__main__':
    for key in sys.argv[1:] or ['speed','cocoron',*(k for k in GAMES if k!='cocoron')]:
        if key=='speed':speed()
        else:game(key)
