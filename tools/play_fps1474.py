# SPDX-License-Identifier: MIT
"""Exercise the supplied V47 boat slot with deterministic Mesen inputs.

Run capture stats sweep report selected move jump to export test_cart1148
checkpoints. Times use a nominal 60 NMI/s, starting at NMI 202, eight NMIs
before input begins. This experiment estimates allocation pressure, not FPS.
"""
from pathlib import Path
from unittest.mock import patch
import sys
from nes_library1458 import save, rom, header
from play_fps1470 import CRC, ref
OUT = Path(__file__).resolve().parents[2]/'probes/nes-window1474/play'
START = 210
N = 3600


def buttons(frame):
    # NES register order, A=bit0 and B=bit1. Opposing directions never coincide.
    if frame < START:
        return 0
    tick = frame - START
    phase = tick % 300
    move = 128 if phase<90 or 225<=phase<276 else 64 if 95<=phase<220 else 0
    return move | int(tick%51<9) | (2 if tick%10<5 else 0)


def capture():
    slot=save(CRC,2,3)
    assert header(slot)==(CRC,0x80000,2,3)
    run=ref.ref.run_script
    def resume(*args,**kwargs):
        path=OUT/'tests/nes-functional/resume.lua'
        script=path.read_text()
        old='emu.addEventCallback(function() emu.setInput({right=frame>=210 and false},0) end,emu.eventType.inputPolled)'
        assert script.count(old)==1 and script.count('local pc=bits(1,0,65535)-2')==1
        script=script.replace('local pc=bits(1,0,65535)-2','local pc=bits(1,0,65535)-1')
        script=script.replace(old,'''local pads={'''+','.join(str(buttons(f)) for f in range(START+N+2))+'''}
emu.addEventCallback(function()
 local v=pads[frame+1] or 0
 emu.setInput({a=v&1~=0,b=v&2~=0,left=v&64~=0,right=v&128~=0},0)
end,emu.eventType.inputPolled)''')
        path.write_text(script)
        import subprocess
        spawn=subprocess.run
        def long_scene(cmd,**options):
            # 60 s in-game includes thousands of full NMI dumps.
            cmd=['--timeout=450' if arg=='--timeout=150' else arg for arg in cmd]
            return spawn(cmd,**dict(options,timeout=480))
        with patch.object(subprocess,'run',long_scene):
            return run(*args,**kwargs)
    with patch.multiple(ref,slot=lambda:slot.read_bytes()[36:],rom=lambda _:rom(CRC)),patch.object(ref.ref,'run_script',resume):
        ref.capture(OUT,'false',START+N-1)


def count(data, height):
    # Approximate compact181 allocation from the captured primary OAM.
    # This estimate omits mapper writes and any mid-frame OAM changes.
    rows=[[] for _ in range(232)]
    active=0
    for i in range(64):
        oy,tile,attr,x=data[4*i:4*i+4]
        y=oy+1
        if y>=232 or y+height<=8:continue
        active+=1
        for row in range(max(y,8),min(232,y+height)):
            if len(rows[row])>=8:continue
            rows[row].append((y+8*((row-y)//8),tile,attr,x,i))
    by_rank=[None]*8
    unique={}
    fragments=0
    for y,row in enumerate(rows):
        for rank,key in enumerate(row):
            if by_rank[rank]!=key[:4]:
                by_rank[rank]=key[:4]
                fragments+=1
            shift=y-key[0]
            assert 0<=shift<8
            unique[key]=unique.get(key,0)|(1<<shift)
    # Reconstruct the primary owner order and all selected lines. Keep
    # distinct owners even for identical descriptors, positions and colors.
    restored=[[] for _ in rows]
    for key,mask in sorted(unique.items(),key=lambda e:e[0][4]):
        for f in range(8):
            if mask&(1<<f):restored[key[0]+f].append(key)
    assert restored==rows and len(unique)<=128
    return active,fragments,len(unique)


def stats(root=OUT):
    import csv,json,statistics
    rows=[]
    chunks=(root/'resume.trace').read_bytes().split(b'END_NMI')
    writes={}
    for line in chunks[-1].splitlines():
        frame,y,x,a,v=line.split()
        if a in (b'2005',b'2006'):
            writes.setdefault(int(frame),[]).append((int(y),int(x),int(a,16),int(v,16)))
    for chunk in chunks[:-1]:
        header,data=chunk.split(b'TRACE\n',1)[1].split(b'\n',1)
        info=list(map(int,header.split()))
        idx=info[0]
        h=16 if info[7]&32 else 8
        rows.append([idx,(idx-202)/60,buttons(idx) if root==OUT else 0,h,*count(data[4096:4352],h),info[8],info[15],info[16],len(writes.get(idx,[]))])
    prefix='stats' if root==OUT else 'idle'
    assert rows[0][0]==202 and rows[-1][0]==(START+N-1 if root==OUT else 1402)
    assert len(rows)==len({r[0] for r in rows}) and all(u[0]<v[0] for u,v in zip(rows,rows[1:]))
    with (OUT/(prefix+'.csv')).open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('index elapsed pad height active fragments unique mask ppu_v ppu_t visible_scroll_writes'.split())
        w.writerows(rows)
    summary=dict(samples=len(rows),missing_nmi=rows[-1][0]-rows[0][0]+1-len(rows),sample_first=rows[0][0],sample_last=rows[-1][0],
                 active_max=max(r[4] for r in rows),rank_max=max(r[5] for r in rows),
                 owner_max=max(r[6] for r in rows),rank_gt128=sum(r[5]>128 for r in rows),
                 owner_gt128=sum(r[6]>128 for r in rows),rank_mean=round(statistics.mean(r[5] for r in rows),3),
                 owner_mean=round(statistics.mean(r[6] for r in rows),3),segments=[])
    print('seen',len(rows),'frag>128',sum(x[5]>128 for x in rows),'worst',sorted(rows,key=lambda x:-x[5])[:4])
    for i,end in [(t,t+5) for t in range(0,60,5)]+[(18,21),(50,60)]:
        block=[r for r in rows if i<=r[1]<end]
        if not block:continue
        runs=[]
        for row in block:
            if row[5]<=128:continue
            if runs and runs[-1][1]+1==row[0]:
                runs[-1][1]=row[0]
            else:runs.append([row[0],row[0]])
        summary['segments'].append(dict(start_s=i,end_s=end,samples=len(block),rank_gt128=sum(row[5]>128 for row in block),
              max_rank=max(row[5] for row in block),max_owners=max(row[6] for row in block),
              longest_rank_overflow=max(runs,key=lambda r:r[1]-r[0],default=[])))
    (OUT/(prefix+'.json')).write_text(json.dumps(summary,indent=2))
    print(summary)
    return rows


def sweep(name,pad):
    """Sample every NMI without screenshots on alternate routes."""
    import json
    src=(OUT/'tests/nes-functional/resume.lua').read_text()
    assert 'local src="'+''.join('\\%03d'%b for b in save(CRC,2,3).read_bytes()[36:])+'"' in src
    src=src[:src.index('local pads={')]+'local pads={'+','.join(str(pad(i)) for i in range(START+N+2))+'}\n'+src[src.index('emu.addEventCallback(function()'):]
    src=src[:src.index('local function ppuwrite')]+src[src.index('emu.addMemoryCallback(function()\n if not initialized'):]
    src=src[:src.index(" local s=emu.getState()",src.index('local function snap'))]+"""
 out:write(string.pack('<I2BB',frame,ctrl,mask))
 dump(m.nesSpriteRam,256)
end
"""+src[src.index('emu.addEventCallback(function()\n frame=frame+1'):]
    (OUT/'tests/nes-functional'/f'{name}.lua').write_text(src)
    with patch.object(ref.ref,'ROOT',OUT):
        data=ref.ref.run_script(name,rom(CRC),name,OUT,disable_db=True,FRAME=202,SU='false',BLANK_NMI='true')
    assert len(data)%260==0
    rows=[]
    for i in range(0,len(data),260):
        frame=int.from_bytes(data[i:i+2],'little')
        rows.append([frame,pad(frame),*count(data[i+4:i+260],16 if data[i+2]&32 else 8)])
    assert [r[0] for r in rows]==list(range(202,START+N))
    (OUT/f'{name}-oam.json').write_text(json.dumps(rows))
    for start,end in [(0,60),(18,21),(50,60)]:
        sample=[r for r in rows if 202+start*60<=r[0]<202+end*60]
        print(name,start,end,len(sample),sum(r[3]>128 for r in sample),max(sample,key=lambda r:r[3]),max(r[4] for r in sample),flush=True)


ROUTES={'stationary':lambda i:0, 'move':lambda i:buttons(i)&192,
        'jump':lambda i:buttons(i)&193,
        'late':lambda i:buttons(i) if i>=2870 or (1200<=i<1700) else 0}


def report():
    import csv,json
    from itertools import groupby
    obj={'nmi_zero':202,'nominal_nmi_per_s':60,'first_pad':START,
         'scope':'Synthetic replay, OAM-only allocation estimate. Excludes CHR banking and changes during visible lines.',
         'routes':{}}
    rows={k:json.loads((OUT/f'{k}-oam.json').read_bytes()) for k in ROUTES}
    with (OUT/'stats.csv').open(newline='') as inp:
        attack=list(csv.DictReader(inp))
        rows['attack']=[[int(r[k]) for k in ('index','pad','active','fragments','unique')] for r in attack]
    for name,records in rows.items():
        assert [r[0] for r in records]==list(range(202,START+N))
        assert all(r[1]==ROUTES.get(name,buttons)(r[0]) and r[4]<=128 for r in records)
        masks=([int(r['mask']) for r in attack] if name=='attack' else (OUT/f'{name}.trace').read_bytes()[3::260])
        assert len(masks)==len(records)
        assert all(m&0x18==0x18 for m,r in zip(masks,records) if r[3]>128)
        segments=obj['routes'][name]=[]
        for start,end in ((0,60),(18,21),(50,60)):
            block=records[start*60:end*60]
            streak=max((list(g) for over,g in groupby(block,key=lambda r:r[3]>128) if over),key=len,default=[])
            entry=dict(start_s=start,end_s=end,n=len(block),max_active=max(r[2] for r in block),
                       max_rank=max(r[3] for r in block),rank_gt128=sum(r[3]>128 for r in block),
                       max_owner=max(r[4] for r in block),owner_gt128=sum(r[4]>128 for r in block),
                       longest_rank_overflow_n=len(streak),
                       longest_rank_overflow_nmi=[streak[0][0],streak[-1][0]] if streak else [])
            if name=='attack':
                entry['visible_scroll_writes']=sorted({int(attack[r[0]-202]['visible_scroll_writes']) for r in block})
                entry['visible_scroll_writes_when_over']=sorted({int(attack[r[0]-202]['visible_scroll_writes']) for r in block if r[3]>128})
            segments.append(entry)
            print(name,start,end,entry['rank_gt128'],len(streak),entry['longest_rank_overflow_nmi'])
    (OUT/'sweep.json').write_text(json.dumps(obj,indent=2))


def selected(name):
    """Extract checkpoints around the worst ranking costs on a surveyed route."""
    import json
    from test_cart1148 import scene
    from rtl_fps1470 import CARTS
    entries=json.loads((OUT/f'{name}-oam.json').read_bytes())
    target=OUT/name
    target.mkdir(exist_ok=True)
    records={}
    if name=='move':
        records.update({row[0]: row for row in entries if 925<=row[0]<=928})
    for t0,t1 in ((18,21),(50,60)):
        frames=[row for row in entries if 202+60*t0<=row[0]<202+60*t1]
        idx=max(frames,key=lambda row:row[3])[0]
        records.update({row[0]:row for row in entries if idx-3<=row[0]<=idx+1})
    template=(OUT/'tests/nes-functional/resume.lua').read_text()
    route=(OUT/'tests/nes-functional'/f'{name}.lua').read_text()
    template=route[:route.index('local function snap')]+template[template.index('local function snap'):]
    template=template.replace('local function snap(a)','local watched={'+','.join('[%d]=true'%i for i in sorted(records))+'}\nlocal function snap(a)\n if not watched[frame] then return end')
    snippet=name+'-selected'
    (OUT/'tests/nes-functional'/(snippet+'.lua')).write_text(template)
    with patch.object(ref.ref,'ROOT',OUT):
        raw=ref.ref.run_script(name,rom(CRC),snippet,target,disable_db=True,FRAME=202,SU='false',BLANK_NMI='true')
    with (target/'tmnt.states').open('wb') as states:
        emitted=[]
        for part in raw.split(b'END_NMI')[:-1]:
            regs,data=part.split(b'TRACE\n')
            hdr,body=data.split(b'\n',1)
            n=int(hdr.split()[0])
            emitted.append(n)
            assert list(count(body[4096:4352],16 if int(hdr.split()[7])&32 else 8))==records[n][2:]
            states.write(regs)
            (target/f'tmnt{n}.trace').write_bytes(data)
            (target/f'tmnt{n}.png').write_bytes(data[data.index(b'\x89PNG'):])
    assert emitted==sorted(records)
    for i in sorted(records):
        assert len(scene('tmnt'+str(i),OUT=target,CARTS=CARTS,GAMES={'tmnt':('vrc4d',CRC)}))==21264
        print(name,records[i],flush=True)


if __name__=='__main__':
    if 'capture' in sys.argv:capture()
    if 'stats' in sys.argv:
        stats()
        stats(OUT.parents[1]/'nes-window1472/water')
    if 'sweep' in sys.argv:
        for name,pad in ROUTES.items():
            sweep(name,pad)
    if 'report' in sys.argv:report()
    if 'selected' in sys.argv:
        for name in sys.argv[sys.argv.index('selected')+1:]:
            assert name in ROUTES
            selected(name)
