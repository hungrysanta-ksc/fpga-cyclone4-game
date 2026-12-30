# SPDX-License-Identifier: MIT
"""Normal / two RAW rows / normal on consecutive X5U slot buffers."""
import json
import sys
from struct import unpack
from unittest.mock import patch
from receiver1458_test import ref,rx,client,OUT,dump
from receiver1458_menu import inventory
import scenes1458cpu as scene

# Bank 0 is the flat capture, bank 1 has a split near the status bar.
CUTS=(127,43,127)


def stream(edition):
    src=client.PROBES/f'nes-window{edition}/candidate'
    a,b=[scene.frame('castle',side) for side in 'ab']
    assert a[1]==b[1] and len(a[0][7])==512 and not b[0][7]
    frames=[b,a,b]
    def run(mode):
        return scene.linked(src,mode,'castle','a',a,frames=frames)
    feed,output,digest=run('release')
    assert run('debug')==(feed,output,digest)
    lut=unpack('<64H',rx.cpu.video.palette())
    rgb=[bytes((c<<3)|(c>>2) for c in ((word>>shift)&31 for shift in (0,5,10))) for word in lut]
    wanted=[b''.join(rgb[x] for x in f[2]) for f in frames]
    offsets=[]
    for (_,scroll,_),cut in zip(output,CUTS,strict=True):
        off,=[i for i,y,*_ in ref.rows(scroll) if y==cut]
        offsets.append(off)
    assert offsets==[5,30,5],offsets
    return feed,output,digest,wanted


def lua(path,test):
    code=ref.lua(path,test)
    for before,after in [
        ('channels==1 and 2 or 18','gen==2 and 30 or 18'),
        ("st['ppu.scanline']==cut-1","st['ppu.scanline']==(gen==2 and 42 or 126)"),
        ('0x8000*((gen-1)&1)+offset','0x8000*((gen-1)&1)+(gen==2 and 30 or 5)'),
        ('0x7f6500+b*0x8000+offset','0x7f6500+b*0x8000+(b==1 and 30 or 5)')]:
        assert code.count(before)==1,before
        code=code.replace(before,after)
    return code


def run(edition,label,mask=0):
    args=stream(edition)
    feed,output,digest,wanted=args
    records={}
    for sha,row in inventory().items():
        name=row['representative']
        dest=OUT/name/label
        source=dump(dest,client.program(name,row['mode'],raw=True))
        assert client.digest(client.read(dest))==sha
        key=f'mixed{mask}'
        with patch.object(rx,'lua',lua),patch.object(rx.c,'PROGRAM',source),patch.object(rx,'verify',ref.verify):
            record=rx.invoke(dest/key,key,feed,output,digest,(2,mask,43,30,True),wanted)
        assert not any(record['errors']) and record['interruptions']==(3 if mask else 0)
        assert record['enable_masks']==[0,18,30],record['enable_masks']
        records[name]=record
        print(name,record['errors'],record['show_lines'],record['enable_masks'],flush=True)
        (OUT/(label+'.json')).write_text(json.dumps(records,indent=2))


if __name__=='__main__':
    run(int(sys.argv[1]),sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 0)
