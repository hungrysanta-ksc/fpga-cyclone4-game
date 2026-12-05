"""Verify both live ARM routes, legacy rejection, L+R, saves and the seven collections."""
from play_cart1136 import *
from check_cart1102 import linked,menu,menu_ids,debug_crc
from audit_cart1104 import audit
from test_nes_compat1125 import check
from nes_compat import Selector,examine
import struct,json
from shutil import copyfile
FOLDERS=('test','nes2','nes3','nes4','nes5','nes6','fixed1')
def windows():
    from test_clip1070 import run
    client=OUT/'client'
    client.mkdir(exist_ok=True)
    base=OUT.parent/'nes-compat1070/client'
    game=bytearray((base/'sink165.sfc').read_bytes())
    program=bytes.fromhex((OUT/'su/sink-program.hex').read_text())
    assert game[:0x13c0]==program[:0x13c0] and game[0x1a40:0x1c00]==program[0x1a40:]
    assert program[0x13c0:0x1400]==game[0x7fc0:0x8000]
    game[:len(program)]=program
    (client/'sink165.sfc').write_bytes(game)
    (client/'body.bin').write_bytes((base/'body.bin').read_bytes())
    rows=run(OUT)
    (OUT/'clip.json').write_text(json.dumps(rows))

def check_launch():
    raw=rom('herc').read_bytes()
    assert debug_crc(raw,PRIOR,0x86,reentry=False)==0
    assert debug_crc(raw,OUT,0x86,reentry=False,initial_image=b'/sd2snes/nes-sx.bi3',resolved=0x8f,image=b"/sd2snes/nes-su.bi3")==b"/sd2snes/nes-su.bi3"
    assert debug_crc(raw,OUT,0x8f,resolved=0x8f)==1

def verify():
    windows()
    for mode in ('debug','release'):
        menu_ids(mode,OUT,0xaa)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1136').encode() in fw)==(mode=='debug')
    check_launch()
    for k in ('herc','dqk'):
        assert not examine(rom(k),Selector(1135),{}).get('board')
        assert examine(rom(k),Selector(1136),{})['board']==GAMES[k][0]
    from check_surom1085 import run,Machine,fat16,classify
    d=rom('dqk').read_bytes()
    assert debug_crc(d,PRIOR,0x84,reentry=False)==0
    assert debug_crc(d,OUT,0x84,reentry=False,initial_image=b'/sd2snes/nes-m5.bi3',image=b'/sd2snes/nes-m5.bi3')==b'/sd2snes/nes-m5.bi3'
    for mode in ('debug','release'):
        cpu=Machine(OUT/mode/'link/src',fat16())
        for i in (8,9,10,11):
            bad=bytearray(d[:16])
            bad[i]^=16
            assert classify(cpu,bad,len(d))!=0x84
    for payload in (d[:-1]+bytes([d[-1]^1]),d[:7]+bytes(9)+d[16:]):
        ok=payload[10]==0x70
        assert debug_crc(payload,OUT,0x84)==int(ok)
        run(0x84,OUT,1,raw=payload,image='/sd2snes/nes-m5.bi3',reject_crc=not ok)
    results={}
    for key in GAMES:
        linked(**dict(ARGS,GAMES={key:GAMES[key]}),state_size=22280 if key=='dqk' else 21264)
        results.update(json.loads((OUT/'arm.json').read_bytes()))
    (OUT/'arm.json').write_text(json.dumps(results,indent=2))

    for name in CARTS:
        menu(OUT,[name],settle=name=='su')
        for kind in ('resume','load','exit','turbo'):
            copyfile(OUT/f'menu-{kind}.log',OUT/f'{name}-menu-{kind}.log')
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=46)
        assert all(r['prior_id']==r['header_id'] for r in rows)
    check(1136)
if __name__=='__main__':verify()
