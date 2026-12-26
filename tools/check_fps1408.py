# SPDX-License-Identifier: MIT
import json,sys,traceback,struct
from zlib import crc32
from play_fps1408 import OUT,rom
from check_boards1312 import select,debug_first_data
from check_nes_retail_return1054 import run
from check_ff3_sd1043 import Machine
from check_nes_pair1054 import drive
GAMES={'jp':(0xba,'b153',2658),'jk':(0xbb,'m5j',3809),'adv':(0xbc,'m5a',2785),'chaos':(0xbd,'fk',3682),'jump':(0xaa,'bnd',2658)}

def check(root,game,*,trace=False):
    chip,name,words=GAMES[game]
    raw=rom(game).read_bytes()
    path='/sd2snes/nes-'+name+'.bi3'
    r={}
    for mode in ('debug','release'):
        src=root/mode/'link/src'
        fw=(src/'obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        select(root,mode,raw,chip,path)
        m=Machine(src,drive(raw))
        m.u.mem_write(m.sym['nes_board_id'],bytes([chip]))
        if 'nes_state_size' in m.sym:assert m.call('nes_state_size',len(raw)-16)==words*8
        r[mode]=len(fw)
    print('selection OK',game,flush=True)
    debug=[] if trace else None
    retail=[] if trace else None
    r['debug_begin']=debug_first_data(root,raw,chip,path,trace_spi=debug)
    print('debug OK',game,flush=True)
    r['retail']=run(chip,root,1,raw=raw,image=path,trace_spi=retail)
    if trace:
        for profile,table in [('debug',debug),('release',retail)]:
            (root/f'{game}-{profile}.spi').write_bytes(b''.join(e for e in table if 0x60<=e[0]<=0x65))
    assert r['retail']['menu_released']
    (root/(game+'-check.json')).write_text(json.dumps(r,indent=2))
    print('PASS',game,flush=True)
if __name__=='__main__':
    bad=[]
    for k in sys.argv[2:] or GAMES:
        try:check(OUT/sys.argv[1],k)
        except Exception:
            traceback.print_exc()
            bad.append(k)
    if bad:raise SystemExit(str(bad))
