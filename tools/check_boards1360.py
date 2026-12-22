# SPDX-License-Identifier: MIT
"""Exercise both physical payloads on each link and the MMC5 menu with a virtual FAT."""
from prepare_boards1360 import OUT,PRIOR,TREE,NAME
from prepare_boards1311 import PROBES
from replay_boards1360 import slot,rom
from check_cart_state1059 import state
from check_cart1102 import menu
from check_boards1312 import select,debug_first_data
from check_nes_retail_return1054 import run
from package_boards1311 import sha
from zlib import crc32
import struct,sys,json

def verify(arm,core):
    prior=PRIOR/'arm01'
    image='/sd2snes/'+NAME
    raw=rom('castle').read_bytes()
    report={}
    for mode in ('debug','release'):
        path=mode+'/link/src/obj-nes-100/firmware.stm'
        old,fw=[(p/path).read_bytes() for p in (prior,arm)]
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(old)==len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1360').encode() in fw)==(mode=='debug')
        if mode=='release':assert fw==old
        select(arm,mode,raw,0x9c,image)
        entry=report[mode]=dict(sha256=sha(fw),flash=len(fw),slots={})
        for k in 'ab':
            data=slot(k)
            for src,dst in [(prior,arm),(arm,prior)]:
                assert state(0x9c,0x7cc9c669,393216,len(data),src,8192,mode,has_battery=False,gameplay=data,restore_root=dst)==data
            entry['slots'][k]=dict(payload_sha256=sha(data),bidirectional=True)
            print('PASS',mode,k,flush=True)
    report['debug']['first_data']=debug_first_data(arm,raw,0x9c,image)
    report['release']['menu_released']=run(0x9c,arm,1,raw=raw,image=image)['menu_released']
    assert report['release']['menu_released']
    (arm/'proof.json').write_text(json.dumps(report,indent=2))
    menu(core,[TREE],client_root=PROBES)
if __name__=='__main__':verify(OUT/sys.argv[1],OUT/sys.argv[2])
