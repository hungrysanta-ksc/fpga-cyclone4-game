# SPDX-License-Identifier: MIT
"""1368 firmware-only test. All SD and hardware endpoints are modelled."""
import hashlib,json,struct,sys
from zlib import crc32
from unittest.mock import patch
from prepare_fps1368 import OUT,BASE,REPO,PROBES
from check_boards1312 import select,debug_first_data
from check_boards1317 import routes
from check_surom1085 import run,state,debug_crc
from prepare_cart1117 import CARTS,GAMES,rom
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans
import check_cart_stage1057 as stage

core=PROBES/'nes-window1348/trial02'
image='/sd2snes/nes-mxr.bi3'
prior=json.loads((REPO/'analysis/nes-boards1365.json').read_bytes())
def sha(data):return hashlib.sha256(data).hexdigest()

def checks(arm,edition=1368,baseline=BASE):
    report={}
    for mode in ('debug','release'):
        rel=mode+'/link/src/obj-nes-100/firmware.stm'
        fw=(arm/rel).read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        assert ((baseline/rel).read_bytes()==fw)==(mode=='release' and (edition<=1370 or edition in (1372,1385,1386)))
        if edition>=1369:
            assert (f'/sd2snes/nes-%s-debug{edition}%s.%s'.encode() in fw)==(mode=='debug')
        else:
            for tag in ('progress','frame','game-last','stop'):
                assert (('nes-'+tag+'-debug1368').encode() in fw)==(mode=='debug')
        report[mode]=dict(sha256=sha(fw),flash=len(fw))
        print(mode,len(fw),flush=True)
    raw=rom('kuro').read_bytes()
    assert crc32(raw)==0x23602799
    for mode in ('debug','release'):
        select(arm,mode,raw,0xa0,image)
    assert debug_crc(raw,arm,0xa0)==1
    report['begin']=debug_first_data(arm,raw,0xa0,image)
    assert report['begin'][-1]==0x61
    report['menu']=run(0xa0,arm,1,raw=raw,image=image,slot_replies=[bytes([0xa0,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
    assert report['menu']['menu_released']
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    print('BEGIN, menu and release timer pass',flush=True)
    payload=(core/'kuro-gameplay.bin').read_bytes()
    assert len(payload)==17168
    for mode in ('debug','release'):
        for src,dst in ((baseline,arm),(arm,baseline)):
            assert state(0xa0,crc32(raw),len(raw)-16,len(payload),root=src,restore_root=dst,mode=mode,
                         has_battery=bool(raw[6]&2),gameplay=payload)==payload
    report['slot_sha256']=sha(payload)
    print('slot both directions pass',flush=True)
    pins=(core/'kuro-pins.txt').read_bytes().splitlines()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    parts=fields('kuro',OUT=core,edition=1348)
    pattern=bytearray(raw[16+2**19:]*2)
    pattern[:4096]=payload[784:4880]
    plans=[]
    for root in (baseline,arm):
        for mode in ('debug','release'):
            r=execute(root,mode,'kuro',parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=inspect_plans({'kuro':pixels},pattern,explicit_alt=True))
            assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
            plans.append(r)
    assert plans.count(plans[0])==4
    report['fixture']=plans[0]
    print('captured gameplay reconstruction pass',flush=True)
    report['routes']=routes(arm,'debug',set(prior['installed_images']),baseline=baseline,replacements={})
    assert not report['routes']['changed']
    print(report['routes'],flush=True)
    (arm/'checks.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':checks(OUT/sys.argv[1])
