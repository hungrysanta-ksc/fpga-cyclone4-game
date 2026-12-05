"""Require post-start save/reload, display and a byte-identical S1ROM FPGA image."""
import json
import struct
from PIL import Image
from check_ff12_slot1066 import boot,fat16
from package_cart1104 import package,passed,digest
from prepare_cart1109 import OUT,PRIOR,BASE,ARGS,CARTS,GAMES,rom
from test_cart1109 import scene
from plan_cart1106 import fields,execute

def battery(mode,payload):
    disk=fat16()
    def start():
        m=boot(OUT,mode,disk,rom('lion').name)
        m.rom(GAMES['lion'][1])
        m.u.mem_write(m.sym['nes_board_id'],bytes([CARTS['s1rom'][0]]))
        m.u.mem_write(m.sym['nes_cart_battery'],b'\2')
        m.u.mem_write(m.sym['nes_cart_bytes'],struct.pack('<I',262144))
        m.flags=0
        m.battery=bytearray(8192)
        return m
    assert len(payload)==8192 and len(set(payload))>1
    m=start()
    m.battery[:]=payload
    assert m.call('nes_menu_state_io',0,0,live=True,instructions=120000000)==1 and m.writes
    m=start()
    assert m.call('nes_restore_boot_battery',instructions=180000000)==1
    assert not m.flags and not m.writes and m.battery==payload
    return digest(m.battery)

def verify():
    assert (OUT/'lion.trace').read_bytes().startswith(b'3600 ')
    evidence=passed('registers-s1rom','PASS MMC1 8192 read/write addresses',OUT)
    assert len(evidence)==2
    replay=passed('replay-1109-lion','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    # Compare the cropped PPU output against the Mesen scene, before SNES conversion.
    rgb={15:(0,0,0),0:(102,102,102),48:(255,254,255),24:(107,109,0),40:(188,190,0),
         16:(173,173,173),6:(108,6,0),37:(254,110,204),54:(254,204,197)}
    reference=Image.open(OUT/'lion.png').convert('RGB')
    pixels=0
    for sample in (OUT/'lion-pins.txt').read_bytes().splitlines():
        _,_,line,dot,color=sample.split()
        x,y=int(dot,16)-2,int(line,16)
        if 8<=y<232 and 0<=x<256:
            assert (y-8)*256+x==pixels and rgb[int(color,16)]==reference.getpixel((x,y))
            pixels+=1
    assert pixels==224*256
    parts=fields('lion',OUT=OUT,edition=1109)
    plans={m:execute(OUT,m,'lion',parts,CARTS=CARTS,GAMES=GAMES) for m in ('debug','release')}
    assert plans['debug']==plans['release'] and plans['debug']['valid']==1 and plans['debug']['plans']
    payload=(OUT/'lion-gameplay.bin').read_bytes()[13072:]
    saved={m:battery(m,payload) for m in plans}
    assert saved['debug']==saved['release']==digest(payload)
    audit=json.loads((OUT/'audit-nes2.json').read_bytes())
    assert [r['crc32'] for r in audit if r['header_id']!=r['prior_id']]==['5d83c1e5']
    return dict(replay=replay,planner=plans,reference_ppu_pixels=pixels,
                battery_bytes=len(payload),battery_reload_sha256=saved)

if __name__=='__main__':
    package(edition=1109,OUT=OUT,PRIOR=PRIOR,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS,
            descriptions={'lion':'Cave after the introductory sequence, SPEAK command, frame 3600'},
            reference_dir=BASE,reuse_fit=BASE,extra=verify())
