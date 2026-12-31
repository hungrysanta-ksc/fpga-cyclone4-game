# SPDX-License-Identifier: MIT
"""Replay complete slot signatures on the exact guard compiled for each board."""
from board_fps1473 import OUT,BASE
from board_fps1471 import OUT as OLD,REPO
from loader_cart1102 import run
from play_fps1473 import HITS, sample, schedule
from itertools import groupby
import re,struct,sys,json


def phase(k,scene,folder='shared'):
    tree=OUT/folder/k
    src=(tree/'nes_live_joint.sv').read_text()
    guard=src[src.index('module nes_sprite_phase1425'):]
    assert guard.count('endmodule')==1 and '.ppu_ce(admit1425 &&' in src
    assert '.fetch(native_obj_low && native_obj_valid)' in src
    if k=='f7u':
        counts,visible=sample(OUT/'bat' if scene=='right' else OUT/'bat'/scene)
        starts=HITS[scene]
        width=32
    else:
        oam=(OLD/scene/'oam.bin').read_bytes()
        counts=[];visible=[]
        for f in range(810):
            objects=[(y,t) for y,t,a,x in struct.iter_unpack('4B',oam[256*f:256*f+256]) if y<231]
            counts.append(sum(min(8,sum(y<row<=y+16 for y,t in objects)) for row in range(8,232,16)))
            visible.append(any(t<128 for y,t in objects))
        starts=[246]
        width=120
    marks=[]
    for i,(n,v) in enumerate(zip(counts,visible)):
        marks.append(f'slots[{i}]={n};hero[{i}]={int(v)};')
    tb=(REPO/'tools/saitest_cart1425.sv').read_text()
    tb=tb.replace('420','0').replace('1450','809').replace('1031','810')
    tb=tb.replace('f<806 || f>870','!('+' || '.join(f'(f>={a} && f<={a+width})' for a in starts)+')')
    tb=tb.replace('f>=806 && f<870',' || '.join(f'(f>={a} && f<{a+width})' for a in starts))
    tb=tb.replace('tick(7,256,1,0);','tick(7,256,1,0);\n   if('+' || '.join(f'f=={a}' for a in starts)+')streak=0;')
    tb=tb.replace('JH',k.upper()).replace('@MARKS@','\n'.join(marks))
    if k=='vrc6' and scene=='still':tb=tb.replace('!seen || !hidden || longest>8','stalls!=0')
    log=run('phase-'+k+'-'+scene,tree,'tb_phase1425',guard+'\n'+tb,'',OUT=OUT)
    observations=[list(map(int,g)) for g in re.findall(r'stride=(\d+) phase=(\d+) accepted=(\d+) skips=(\d+) visible=(\d+) hidden=(\d+) longest=(\d+)',log)]
    assert len(observations)==10
    for stride,offset,accepted,skips,seen,hidden,longest in observations:
        if k=='f7u':
            data=schedule(counts,visible,starts,stride,offset,2)
            assert [accepted,skips,seen,seen+hidden]==[data['accepted'],len(data['skips']),sum(data['shown']),sum(data['total'])]
            assert data['longest_hidden']<=4
        elif scene=='still':assert not skips
        else:
            ready=offset
            last=-1
            streak=0
            hits=[]
            for f in range(810):
                delta=(counts[f-1]-counts[f-2])%16 if f>=2 else 0
                if not 2<=delta<=14:streak=0
                if f<ready:continue
                switch=(f-last)%2
                if not switch and streak==3:continue
                streak=streak+1 if 2<=delta<=14 and not switch else 0
                last=f;ready=f+stride
                if 246<=f<366:hits.append(visible[f])
            assert seen==sum(hits) and seen+hidden==len(hits)
            assert longest==max(len(list(g)) for _,g in groupby(hits))<=4
    print(k,scene,observations[1:3],flush=True)
    (OUT/f'{k}-{scene}.json').write_text(json.dumps(observations))


if __name__=='__main__':
    for arg in sys.argv[1:]:
        if arg=='bat':
            for scene in HITS:phase('f7u',scene)
        elif arg=='akuma':
            for scene in ('left8','still'):phase('vrc6',scene)
        elif arg=='lease':
            for k in ('vrc6','f7u'):
                ref=(OUT/'active'/k/'nes_capture_lease201.sv').read_text()
                tb=(REPO/'tools/lease_fps1473.sv').read_text()
                log=run('lease-'+k,OUT/'shared'/k,'tb_lease1473',
                        ref.replace('module nes_capture_lease201(', 'module reference1473(')+tb,
                        'nes_capture_lease201',OUT=OUT)
                print(next(line for line in log.splitlines() if 'PASS lease' in line))
        elif arg in ('hold','shift','monitor'):
            names=['nes_run_observer134','nes_screen_status151']
            src=''.join((OUT/'active/vrc6'/(n+'.sv')).read_text().replace('module '+n+'(', 'module '+n+'_ref(')+'\n' for n in names)
            tb=(REPO/'tools/shift_fps1473.sv').read_text()
            if arg=='monitor':
                tb=tb.replace('bit clk,reset','bit drive_reset,clk,reset')
                tb=tb.replace('s0(.selected','s0(.bus_drive(bus_drive&&!drive_reset),.selected')
                tb=tb.replace('{cpu_sample,core_reset,active', '{drive_reset,bus_drive,cpu_sample,core_reset,active')
            log=run(arg+'-vrc6',OUT/arg/'vrc6','tb_shift1473',src+tb,
                    ' '.join(names+['nes_menu_reply','nes_display1010']),OUT=OUT)
            print(next(line for line in log.splitlines() if 'PASS snapshot' in line))
        elif arg=='spi':
            import check_boot1470 as boot
            from unittest.mock import patch
            class Sources:
                def __truediv__(self,name):
                    return OUT/str(name).replace('fit-epoch/inputs','active/vrc6')
            def compare(name,tree,top,tb,modules,**kw):
                tb=tb.replace('[20:0] tag','[19:0] tag').replace('[20:0] aa','[19:0] aa')
                tb=tb.replace("21'h140000,","20'h60000,").replace("21'hfffff","20'h3ffff").replace("21'h100000","20'h40000").replace("21'h13ffff","20'h5ffff")
                return run('boot-vrc6',OUT/'serial/vrc6',top,tb,modules,OUT=OUT)
            with patch.multiple(boot,run=compare,OUT=Sources()):boot.test()
        else:raise ValueError(arg)
