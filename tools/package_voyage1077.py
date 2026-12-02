"""Validate both linked ARM loaders with the supplied on-card file and pack the fitted board."""
import hashlib
import json
import re
import struct
import zlib
from pathlib import Path

from check_ff12_slot1066 import boot, install, load
from check_ff3_sd1043 import fat16
from check_nes_retail_return1054 import run
from package_voyage1073 import programmer, timing
from package_voyage1074 import build_archives
from prepare_voyage1073 import ROOT
from prepare_voyage1077 import BASE, OUT
from probe_exrom1072 import GAMES

SLOT='806521a1-140000-1a-Daikoukai .nsv'

def linked(slot):
    title,crc=GAMES['voyage']
    verified={}
    for mode in ('debug','release'):
        disk=fat16()
        def mount():
            m=boot(OUT,mode,disk,title)
            m.rom(crc)
            m.u.mem_write(m.sym['nes_board_id'],bytes([0x8c]))
            m.u.mem_write(m.sym['nes_cart_bytes'],struct.pack('<I',0x140000))
            m.state=bytearray(len(slot)-36)
            return m
        install(mount(),slot,SLOT)
        m=mount()
        assert load(m,0)==1 and bytes(m.state)==slot[36:] and m.flags==0
        verified[mode]=len(m.state)
    return verified

def package():
    slot=(Path.home()/'Downloads'/SLOT).read_bytes()
    arm=linked(slot)
    report={}
    pics=[]
    for mode in ('base','candidate'):
        path=OUT/('slot-'+mode)
        log=(path/'resume-5-vsim.log').read_text(errors='replace')
        assert '# PASS Voyage physical slot' in log
        if mode=='candidate':
            assert '# FF3 restored=1 visible pixels=122880' in log
        pic=(path/'slot.pic').read_bytes()
        assert len(pic)==122880
        pics.append(pic)
        report[mode]=dict(mapper=re.search(r'SLOT after load (.+)',log)[1],
                          colors=len(set(pic)),sha256=hashlib.sha256(pic).hexdigest())
    # Compare both PPU fields against the two replays captured before the
    # SPI shifter was shared, including the damaged baseline control.
    assert report["base"]["sha256"]=="22a1bae7ece7c685907f0441dfc8b834e7b7de1861e2869508488fc5ed16b8a0"
    assert report["candidate"]["sha256"]=="6785551a3f6e504e7c87fbdf7956e22904703e98fe2a4c7951f641ac7ed0dd53"
    diff=sum(a!=b for a,b in zip(*pics))
    from PIL import Image
    palette_source=(OUT/'debug/link/src/nes_palette165.inc').read_text()
    palette=[int(v) for v in re.findall(r'\d+',palette_source.split('{')[-1].split('}')[0])]
    assert len(palette)==64
    panel=Image.new('RGB',(512,240))
    for i,buf in enumerate(pics):
        frame=Image.new('RGB',(256,240))
        frame.putdata([tuple(((palette[v]>>k)&31)*255//31 for k in (0,5,10)) for v in buf[61440:]])
        panel.paste(frame,(256*i,0))
    panel.save(OUT/'1076-1077-slot.png')
    for phase in (0,1):
        log=(OUT/f'window-{OUT.name}-{phase}.log').read_text(encoding='utf-8')
        assert '# PASS Voyage' in log and '# WINDOW' in log
    game,crc=GAMES['voyage']
    raw=(Path.home()/'Downloads/test'/game).read_bytes()
    assert zlib.crc32(raw)==crc
    menu=run(0x8c,OUT,1,raw=raw,image='/sd2snes/nes-ex5.bi3')
    assert menu['menu_released']
    fit_dir=OUT/'fit-end'
    result=dict(edition=1077,previous=1076,slot_sha256=hashlib.sha256(slot).hexdigest(),
                arm=arm,restored=report,changed_pixels=diff,menu=menu)
    markers={
        "stream-guards":"PASS", "stream-boot":"PASS",
        "stream-linked":"2785 words each direction",
        "loader-admission":"PASS 4096 READY transitions",
        "loader-load":"1310720 accepted bytes",
    }
    for name,marker in markers.items():
        log=(OUT/(name+".log")).read_text(errors="replace")
        assert marker in log and "# Errors: 0," in log, name
    fit=timing(fit_dir)
    image,pgm=programmer(fit_dir,OUT,1077)
    old=json.loads((ROOT/'analysis/nes-voyage1076.json').read_bytes())
    archives=build_archives(old,BASE,OUT,1077,image)
    result.update(fit=fit,programmer=pgm,archives=archives,tests=markers,physical=False)
    (ROOT/'analysis/nes-voyage1077.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())

if __name__=='__main__':
    package()
