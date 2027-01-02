# SPDX-License-Identifier: MIT
"""Replay the VRC6 collision OAM and compare the retimed boot paths."""
from board_fps1471 import OUT,REPO
from unittest.mock import patch
from loader_cart1102 import run
import check_boot1470 as boot
import check_control1470 as ctl
import json,struct,re
from itertools import groupby


def predict(counts,scene,stride,offset):
    # Independent field-index model. The signature available at the
    # admission edge describes the last two completed source fields.
    ready=offset
    last=-1
    streak=skips=accepted=0
    hits=[]
    for f in range(len(counts)):
        delta=(counts[f-1]-counts[f-2])%16 if f>=2 else 0
        if not 4<=delta<=12:streak=0
        if f<ready:continue
        switch=(f-last)%2
        if not switch and streak==3:
            skips+=1
            continue
        streak=streak+1 if 4<=delta<=12 and not switch else 0
        last=f
        ready=f+stride
        accepted+=1
        if 246<=f<366:hits.append(f%2 if scene=='left8' else 1)
    longest=max(len(list(g)) for _,g in groupby(hits))
    return [stride,offset,accepted,skips,sum(hits),len(hits)-sum(hits),longest]


def phase(folder='hit'):
    src=(OUT/folder/'vrc6/nes_live_joint.sv').read_text()
    guard=src[src.index('module nes_sprite_phase1425'):]
    assert guard.count('endmodule')==1
    ref=(REPO/'tools/saitest_cart1425.sv').read_text()
    report={}
    for k in ('left8','still'):
        oam=(OUT/k/'oam.bin').read_bytes()
        assert len(oam)==810*256
        marks=[];counts=[]
        for f in range(810):
            objs=[(y,tile) for y,tile,attr,x in struct.iter_unpack('4B',oam[256*f:256*(f+1)]) if y<231]
            hero=sum(t<128 for y,t in objs)
            if k=='left8' and 246<=f<366:assert hero==(4 if f%2 else 0)
            count=sum(min(8,sum(y<row<=y+16 for y,t in objs)) for row in range(8,232,16))
            counts.append(count)
            marks.append(f'slots[{f}]={count};hero[{f}]={int(hero>0)};')
        tb=ref.replace('420','0').replace('1450','809').replace('1031','810')
        tb=tb.replace('806','246').replace('870','366')
        tb=tb.replace('JH','VRC6').replace('@MARKS@','\n'.join(marks))
        if k=='still':
            tb=tb.replace('!seen || !hidden || longest>8','stalls!=0')
        log=run('phase-'+k,OUT/folder/'vrc6','tb_phase1425',guard+'\n'+tb,'',OUT=OUT)
        schedules=[list(map(int,g)) for g in re.findall(r'stride=(\d+) phase=(\d+) accepted=(\d+) skips=(\d+) visible=(\d+) hidden=(\d+) longest=(\d+)',log)]
        expected=[predict(counts,k,n,d) for n in range(1,5) for d in range(n)]
        assert schedules==expected,(schedules,expected)
        report[k]=schedules
        print(k,schedules[1:3],flush=True)
    (OUT/'phase.json').write_text(json.dumps(report,indent=2))


def epoch(folder='hit'):
    def compare(name,tree,top,tb,modules,**kw):
        tb=tb.replace("21'h140000","20'h60000").replace("dut.low_full1470=0;dut.high_full1470=0;","dut.at_limit=0;")
        tb=re.sub(r'if\(dut.low_full1470.*?;',"""if(dut.at_limit!==(&dut.serial))$fatal(1,"limit");""",tb)
        return run('epoch-vrc6',OUT/folder/'vrc6',top,tb,modules,OUT=OUT)
    class Sources:
        def __truediv__(self,name):
            return OUT/str(name).replace('ex5/fit/inputs','active/vrc6')
    with patch.multiple(ctl,run=compare,OUT=Sources()):ctl.epoch()


def check_read(folder='timed'):
    def compare(name,tree,top,tb,modules,**kw):
        tb=tb.replace('[20:0] tag','[19:0] tag').replace('[20:0] aa','[19:0] aa')
        tb=tb.replace("21'h140000,","20'hc0000,,").replace("21'hfffff","20'h7ffff").replace("21'h100000","20'h80000").replace("21'h13ffff","20'hbffff")
        return run('boot-sh2u',OUT/folder/'sh2u',top,tb,modules,OUT=OUT)
    class Sources:
        def __truediv__(self,name):
            return OUT/str(name).replace('fit-epoch/inputs','active/sh2u')
    with patch.multiple(boot,run=compare,OUT=Sources()):boot.test()


def select():
    def compare(name,tree,top,tb,modules,**kw):
        return run('select-gim',OUT/'active/gim',top,tb,modules,OUT=OUT)
    with patch.object(ctl,'run',compare):ctl.select()
