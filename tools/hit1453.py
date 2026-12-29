# SPDX-License-Identifier: MIT
"""Trace the repeated K generation-10 Tenchi II defensive shakes.

route 1800, phases, scenes 908 912 916 918 919 920 1238 1239 1406 1407. Run hit1453.ps1
through the temporary Questa wrapper. Compare 1452 and candidate with
"check column" and "check candidate", then "flat column", "flat candidate", "extended column" and
"extended candidate". "initial" accumulates the pixels and lines
affected when both the manual scroll and the following 1, 2 or 3
HDMA groups use the previous frame's final scroll. "hdma_only" holds
the CPU primer. "split" holds the last scroll before y132. These are
fault injections, not observations of the physical SNES bus. ROMs and
snapshots stay private. Run "guard column" and "guard candidate"
for a directed ring-wrap with nonblank tiles on the previously visible page.
"""
import hit1452 as prev
import sys,json

OLD=prev.ROOT
ROOT=OLD.parents[1]/'nes-window1453/hit'
ROOT.mkdir(exist_ok=True,parents=True)
prev.ROOT=ROOT

def phases():
    events=prev.events()
    moves={n:tuple(int(v,16) for _,_,a,v in lines if a=='2005') for n,lines in events.items()}
    starts=[n for n,m in moves.items() if m==(3,0) and moves[n-1]==(0,0)]
    assert starts==[907,923,1238,1254,1402,1418]
    assert all(moves[n+i]==p for n in starts for i,p in enumerate([(3,0)]*4+[(3,237)]*4+[(0,237)]*4+[(0,0)]*4))
    irq={}
    for n in starts:
        for i in range(n,n+16):
            xy=[(int(y),int(d)) for y,d,a,v in events[i] if a=='2000' and v=='91' and int(y)<240]
            assert len(xy)==1,(i,xy)
            irq[i]=xy[0]
    assert all(138<=y<=139 for y,x in irq.values())
    r=dict(starts=starts,phase_length=4,delayed=[n for n,(y,x) in irq.items() if y==139],
           observed_switch=sorted(set(irq.values())))
    windows=[i for n in starts[::2] for i in range(n-5,n+34)]
    assert len(windows)==117 and not any(a=='2007' for i in windows for _,_,a,_ in events[i])
    r['sampled_frames_without_ppudata_writes']=len(windows)
    print(r)
    (ROOT/'phases.json').write_text(json.dumps(r))


def load(n):
    from PIL import Image
    from collections import Counter,defaultdict
    from replay_fps1432 import fields
    root=OLD if n in (907,911,915,919) else ROOT
    prev.setup(root/str(n))
    sim=root/str(n)/'live'
    rows=[s.split() for s in (sim/'dqk-events.txt').read_text().splitlines()]
    regs=[(y,d,a,v) for k,y,d,a,v in rows if k=='W']
    ref=prev.events()[n]
    assert [(a,v) for y,d,a,v in regs]==[(a,v) for y,d,a,v in ref]
    assert not any(k=='C' for k,y,d,a,v in rows)
    dots=[(int(y)-int(ry))*341+int(d)-int(rd)
          for (y,d,a,v),(ry,rd,ra,rv) in zip(regs,ref)]
    pix=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,(sim/'dqk-pins.txt').read_bytes().splitlines())
              if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pix)==57344
    # The shot at the next NMI already contains the completed frame.
    # A second NMI crosses a pose change after 918, so it cannot be used.
    with Image.open(ROOT/str(n+1)/f'nmi{n+1}.png') as im:
        rgb=im.convert('RGB').tobytes()[8*768:232*768]
    hist=defaultdict(Counter)
    for i,c in enumerate(pix):hist[c][rgb[3*i:3*i+3]]+=1
    miss=len(pix)-sum(max(c.values()) for c in hist.values())
    assert not miss,(n,miss)
    raw=int(n==918)
    assert f'PASS replay normal={224-raw} blank=0 raw={raw} clip=0 valid=1' in (sim/'replay-1338-dqk-vsim.log').read_text(errors='replace')
    parts=fields('dqk',OUT=sim,edition=1338)
    info=dict(nmi=n,reference=n+1,pixels=len(pix),mismatch=miss,chr_writes=0,
              bus_writes=len(regs),raw=raw,dot_range=[min(dots),max(dots)],exceptions=len(parts[3]))
    print(info,flush=True)
    return (parts,bytes(prev.base.native()[1800:9992]),pix),info


def start_faults(arm,mode,frames):
    import replay_fps1432 as cpu
    from unittest.mock import patch
    from struct import unpack_from
    real=cpu.picture
    previous=None
    losses=[]
    in_picture=False
    def observe(parts,bank,scroll,oam,count):
        nonlocal previous,in_picture
        if parts[7] and len(scroll)<=1121:
            # The ARM converts a solid captured line into a normal map
            # row. Reconstruct it from the actual map and tiles, using
            # the common output mask of the surrounding unpatched rows.
            y,=[i for i,r in enumerate(parts[4]) if (r>>49)&1]
            assert set(parts[7])=={parts[5][0]}
            assert (parts[4][y-1]>>36)&255==(parts[4][y+1]>>36)&255
            parts=[v[:] for v in parts]
            parts[4][y]=parts[4][y-1]
            parts[7]=[]
        normal=real(parts,bank,scroll,oam,count)
        if in_picture:return normal
        in_picture=True
        entries={}
        y=i=0
        while scroll[i]:
            entries[y]=i
            y+=scroll[i]
            i+=5
        assert y==224
        first=scroll[1:5]
        old=previous or first
        previous=scroll[i-4:i]
        def miss(line,number,prior):
            if line not in entries:return None
            stale=bytearray(scroll)
            at=entries[line]
            for j in range(at,min(i,at+5*number),5):stale[j+1:j+5]=prior
            if stale==scroll:return [0,0]
            wrong=real(parts,bank,stale,oam,count)
            mismatch=[i for i,(a,b) in enumerate(zip(normal,wrong)) if a!=b]
            return [len(mismatch),len(set(i//256 for i in mismatch))]
        def test(line,prior):
            return [miss(line,n,prior) for n in (1,2,3)]
        # M5U has a CPU scroll primer during VBlank and a subsequent HDMA
        # at line 0. The stale source requires *both* to be ineffective.
        split=entries.get(132)
        losses.append(dict(hv=unpack_from('<HH',first),entry_lines=scroll[0],
            changed=old!=first,initial=test(0,old),hdma_only=test(0,first),
            split=test(132,scroll[split-4:split]) if split is not None else None))
        return normal
    # Intercept the one normal view before the 1451 line-stress variants.
    original=cpu.Trial.play_frame
    def begin(*args,**kwargs):
        nonlocal in_picture
        in_picture=False
        return original(*args,**kwargs)
    play=cpu.play
    def changes(*args,**kwargs):
        kwargs['dirty_pages']=[255 if i==0 or f[1]!=frames[i-1][1] else 0 for i,f in enumerate(frames)]
        return play(*args,**kwargs)
    with patch.object(cpu,'play',changes),patch.object(cpu,'picture',observe),patch.object(cpu.Trial,'play_frame',begin):
        out=prev.base.transfer(arm,mode,frames)
    assert len(losses)==len(frames)
    out['faults']=losses
    for key in ('initial','hdma_only','split'):
        values=[x[key] for x in losses if x[key] is not None]
        out[key]=[[sum(entry[i][j] for entry in values) for j in (0,1)] for i in range(3)]
        print(mode,key,out[key],flush=True)
    return out


def check(name,kind):
    root=OLD.parent if name=='column' else ROOT.parent
    numbers=[919,919]+[907,907,911,911,915,915,919,919]*2
    if kind=="extended":
        # Independent NMI snapshots, ordered to exercise wrap, a late
        # bank change and two subsequent enemy hits. Mark every changed
        # CHR body dirty, including when moving between independent NMIs.
        numbers=[919,907,911,918,919,1238,1238,1406,1406,919,919]
    elif kind=='flat':
        numbers=[915,915,918,918,915,915,918,915]
    images={n:load(n) for n in sorted(set(numbers))}
    frames=[images[n][0] for n in numbers]
    assert len({f[1] for f in frames})==(3 if kind=='extended' else 1)
    if kind=='flat':assert len({f[2] for f in frames})==1
    prefix=kind+'-' if kind!='check' else ''
    for mode in ('release','debug'):
        data=start_faults(root/name,mode,frames)
        data['nmi']=numbers
        data['captures']=[f[1] for f in images.values()]
        data['dirty_batches']=[i for i,f in enumerate(frames) if not i or f[1]!=frames[i-1][1]]
        data['split_cases']=sum(item['split'] is not None for item in data['faults'])
        assert not any(value for pair in data['hdma_only'][:1] for value in pair)
        if kind=='check':
            assert data['split_cases']==len(frames)
            assert data['initial'][0][0]==(28008 if name=='column' else 0)
            assert data['split'][1][0]==(104662 if name=='column' else 0)

        if name!='column':
            old=json.loads((ROOT/f'{prefix}column-{mode}.json').read_text())
            assert old['report']['pixels_sha256']==data['report']['pixels_sha256']
            assert all(not any(pair) for key in ('initial','hdma_only','split') for pair in data[key])
        (ROOT/f'{prefix}{name}-{mode}.json').write_text(json.dumps(data))
        if mode=='release':release=data
        else:assert data==release


def guard(name):
    # One row up places the folded blank over the previously visible
    # bottom map row. Put a nonblank tile in its last two visible cells
    # so that inadvertently keeping the common X bias is observable.
    # The first two synthetic frames seed both banks. Only the final
    # two are original captured rows with an independent pin reference.
    arm=(OLD.parent if name=='column' else ROOT.parent)/name
    (p,pattern,_),_=load(915)
    current,_=load(918)
    p[4]=[r+32 for r in p[4]]
    assert 0x41d5 in p[0]
    p[0][-3:-1]=[0x41d5]*2
    frames=[(p,pattern,None)]*2+[current,current]
    for mode in ('release','debug'):
        out=start_faults(arm,mode,frames)
        line=[next(v[2:] for v in event['phases'] if v[0]==131) for event in out['events'][2:]]
        assert all(h==0 for h,v in line)
        out['guard_rows']=line
        out['pin_checked_frames']=2
        (ROOT/f'guard-{name}-{mode}.json').write_text(json.dumps(out))
        if mode=='release':release=out
        else:assert out==release
        print(mode,'directed offscreen guard',line)

if __name__=='__main__':
    if sys.argv[1]=='phases':phases()
    elif sys.argv[1]=='guard':guard(sys.argv[2])
    elif sys.argv[1] in ('check','extended','flat'):check(sys.argv[2],sys.argv[1])
    else:prev.__file__=__file__;prev.action()
