# SPDX-License-Identifier: MIT
"""Korean Tenchi II generation 10. Sample the four phases of an enemy hit.

Run from repository root with the 1451 prerequisites. Reproduction order:
  route 1800
  shake
  scenes 907 909 911 913 915 917 919 921
  (run hit1452.ps1 using the project's temporary FLOAT wrapper)
  stress beta 919 919 907 907 911 911 915 915 919 919
  stress final 919 919 907 907 911 911 915 915 919 919
  stress column 919 919 907 907 911 911 915 915 919 919
  prior beta / final / column (one command per profile)
  loop beta / final / column (one command per profile)

Beta is the archived 1451 ARM. Each Mesen NMI state starts a separate RTL
capture. The ARM is continuous across replayed frames, with two display
banks. Repeat each pose twice for a 30 FPS workload at four NES frames
per pose, using the unshaken phase as a cold start. Relative packet
costs and injected HDMA faults do not measure frame rate or CRT output.
"""
import battle1451 as base
from battle1450 import CRC,DL,ROM,crc32,unpack
from collections import defaultdict,Counter
import sys
ROOT=base.ROOT.parents[1]/'nes-window1452/hit'

def slot():
    raw=(DL/'f0bb7202-100000-1b-Tenchi o K (2).nsv').read_bytes()
    s=raw[36:]
    assert len(s)==22280 and unpack('<9I',raw[:36])==(0x5353454e,1,CRC,0x100000,1,22280,10,crc32(s),crc32(raw[:32]))
    assert crc32(ROM.read_bytes())==CRC and s[8:11]==bytes.fromhex('bac2c9')
    return s

def setup(root):
    base.ROOT=root
    base.slot=slot

def route(n):
    setup(ROOT)
    base.route(n)


def scene(n):
    setup(ROOT/str(n))
    base.route(n,True)

def rtl(n):
    setup(ROOT/str(n))
    base.rtl()


def events():
    lines=(ROOT/'events.txt').read_text().splitlines()
    byframe=defaultdict(list)
    for f,y,d,a,v,pc in map(str.split,lines):
        byframe[int(f)].append((y,d,a,v))
    return byframe

def shake():
    byframe=events()
    phases=Counter()
    samples=[]
    for f,line in byframe.items():
        p=tuple(int(v,16) for y,d,a,v in line if a=='2005')
        phases[p]+=1
        if p!=(0,0):samples.append(f)
    print(phases,samples)
    assert phases==Counter({(0,0):1727,(3,0):24,(3,237):24,(0,237):24})
    assert all(any(y=='138' and a=='5204' and v=='00' for y,d,a,v in line) for line in byframe.values())

def capture(n):
    from PIL import Image
    from replay_fps1432 import fields
    setup(ROOT/str(n))
    live=base.ROOT/'live'
    rows=[s.split() for s in (live/'dqk-events.txt').read_text().splitlines()]
    ref=events()[n]
    regs=[(y,d,a,v) for k,y,d,a,v in rows if k=='W']
    assert [(a,v) for y,d,a,v in regs]==[(a,v) for y,d,a,v in ref]
    dots=[(int(y)-int(ry))*341 + int(d)-int(rd) for (y,d,a,v),(ry,rd,ra,rv) in zip(regs,ref)]
    print('bus dot range',min(dots),max(dots))
    state=base.native()
    writes={int(a,16):int(v,16) for k,y,d,a,v in rows if k=='C'}
    pix=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,(live/'dqk-pins.txt').read_bytes().splitlines())
              if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pix)==57344
    # End-frame callback exposes the completed picture two samples after
    # the NMI seed. Different NES palette entries may map to the same RGB.
    with Image.open(ROOT/str(n+2)/f'nmi{n+2}.png') as image:
        rgb=image.convert('RGB').tobytes()[8*768:232*768]
    hist=defaultdict(Counter)
    for i,c in enumerate(pix):hist[c][rgb[i*3:i*3+3]]+=1
    best={c:h.most_common(1)[0][0] for c,h in hist.items()}
    miss=[i for i,c in enumerate(pix) if best[c]!=rgb[i*3:i*3+3]]
    print('frame',n,'pixels',len(pix),'mismatch',len(miss),'colors',len(hist),len(set(best.values())),'events',len(ref),'CHR writes',len(writes),flush=True)
    if miss:print(Counter(i//256 for i in miss).most_common(14))
    assert not miss
    assert not writes
    assert 'PASS replay normal=224 blank=0 raw=0 clip=0 valid=1' in (live/'replay-1338-dqk-vsim.log').read_text(errors='replace')
    parts=fields('dqk',OUT=live,edition=1338)
    print('parts',list(map(len,parts)),parts[3][:12],parts[1][125:148],flush=True)
    return parts,bytes(state[1800:9992]),pix

def probe(numbers):
    from prepare_cart1451 import ARM
    frames=[capture(n) for n in numbers]
    assert len(set(v[1] for v in frames))==1
    out=base.transfer(ARM,'release',frames)
    print(out['events'])


def clean(frame):
    # Model a later IRQ avoiding the mixed second cell of the first
    # split row. Both possible tags index blank tiles and have the same
    # palette, so this variation has an identical expected visible image.
    parts,pattern,pix=frame
    if not parts[3]:return frame
    assert len(parts[3])==1 and parts[3][0]>>8==0x5439
    assert not any(pattern[160:176]+pattern[4256:4272])
    alt=[v[:] for v in parts]
    assert alt[0][17*33+1]==0xc10a
    alt[3]=[]
    alt[0][17*33+1]=0xc00a
    return alt,pattern,pix

def stress(numbers,arm_name='beta'):
    from prepare_cart1451 import ARM
    import json
    images={n:capture(n) for n in sorted(set(numbers))}
    assert len(set(f[1] for f in images.values()))==1
    root=ARM if arm_name=='beta' else ROOT.parent/arm_name
    phase=[images[n] for n in numbers]
    variants={'real':phase,'clean':[clean(f) for f in phase],
              'switch':[clean(f) if i%4 in (0,3) else f for i,f in enumerate(phase)]}
    for mode in ('release','debug'):
        facts={}
        for test,frames in variants.items():
            out=base.transfer(root,mode,frames)
            info=out['report']
            trace=info['trace'][2:]
            dirty=[r[4] for r in trace]
            late=[sum(r[3] for r in e['late']) for e in out['events']]
            print(arm_name,mode,test,'rows',dirty,'total',sum(dirty),'bytes',sum(r[3] for r in trace),'late',late,flush=True)
            out['phases_nmi']=numbers
            out['exceptions']=[len(f[0][3]) for f in frames]
            facts[test]=out
            if test=='real':digest=info['pixels_sha256']
            else:assert digest==info['pixels_sha256']
        (ROOT/f'{arm_name}-{mode}.json').write_text(json.dumps(facts))
        if mode=='release':prior=facts
        else:assert facts==prior


def check_extra(name,prior):
    from prepare_cart1451 import ARM
    import replay_fps1432 as cpu
    import json
    if prior:
        # First engagement from generation 8, attacker's side.
        pattern,pixels=base.compare()
        p=cpu.fields('dqk',OUT=base.ROOT/'live',edition=1338)
        frame=(p,pattern,pixels)
        alt=clean(frame)
        frames=[frame,alt,frame,frame,alt,alt]
        tag='old'
    else:
        # A second turn of the same four sampled poses, with both banks
        # already exposed to all horizontal and vertical offsets.
        poses={n:capture(n) for n in (907,911,915,919)}
        frames=[poses[n] for n in [919,919]+[907,907,911,911,915,915,919,919]*2]
        assert len(set(f[1] for f in frames))==1
        tag='loop'
    expected=None
    for arm in (ARM,ROOT.parent/name):
        for mode in ('release','debug'):
            out=base.transfer(arm,mode,frames)
            digest=out['report']['pixels_sha256']
            if expected is None:expected=digest
            assert digest==expected
            losses=[sum(r[3] for r in e['late']) for e in out['events']]
            assert not any(losses)
            trace=out['report']['trace']
            print(tag,arm.name,mode,[r[4] for r in trace],sum(r[3] for r in trace[-8:]))
            (ROOT/f'{tag}-{arm.name}-{mode}.json').write_text(json.dumps(out))
            if mode=='release':release=out
            else:assert out==release

def action():
    task=sys.argv[1]
    if task=='route':route(int(sys.argv[2]))
    elif task in ('prior','loop'):check_extra(sys.argv[2],task=='prior')
    elif task=='shake':shake()
    elif task=='stress':stress([int(n) for n in sys.argv[3:]],sys.argv[2])
    elif task=='probe':probe([int(n) for n in sys.argv[2:]])
    elif task=='scene':scene(int(sys.argv[2]))
    elif task=='scenes':
        import subprocess,concurrent.futures
        def launch(n):
            subprocess.run([sys.executable,'-Bu',__file__,'scene',n],check=True)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:list(pool.map(launch,sys.argv[2:]))
    elif task=='rtl':
        for n in sys.argv[2:]:
            print(n,flush=True)
            rtl(int(n))
if __name__=='__main__':action()
