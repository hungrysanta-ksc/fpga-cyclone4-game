# SPDX-License-Identifier: MIT
"""Replay packet arrival, SEAL pickup, DMA completion, VBlank and display separately."""
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from prepare_fps1423 import ARM, BASE, RTL, TREE, OUT
from replay_fps1421 import scenes as earlier,PHASES
import replay_fps1418 as cpu
import stream_fps1417 as stream
import json,sys

def root(k):
    k=k.removesuffix('_spi')
    return BASE if k=='tight' else OUT/k

def scenes(name):
    if name=='beam':name='pair'
    if name in ('pair','wide'):
        from capture_fps1422 import entry,mid
        return (entry if name=='pair' else mid)()
    if name in ('aligned','fractional'):
        # Refill both banks from the two immediately preceding scroll frames.
        # This short timing run is separate from the full 179-frame pixel test.
        from scroll_fps1423 import source,cut
        start=2456+int(name=='aligned')
        seq=[]
        for k in range(start-4,start+16,2):
            frame,pattern,_=source(k)
            assert pattern==source(start)[1]
            cut.append(seq,frame,k!=start-4)
        return seq
    return earlier(name)

PHASES=PHASES+((18000,16),(19000,16),(34000,16),(36000,16))
original=cpu.instrument
def split(script):
    script=original(script)
    assert script.count('local function instruction(a)')==1
    script=script.replace('local function instruction(a)',"""local port,count,issued
local function instruction(a)
  if port and emu.getState().masterClock>issued then event('done',port,count);port=nil end""")
    script=script.replace('   event("dma",',"""   if dma[b+1]~=128 then
    issued=emu.getState().masterClock;port=dma[b+1];count=(dma[b+5] or 0)+256*(dma[b+6] or 0)
   end
   event("dma",""")
    script=script.replace('event("head",index,p(0),p(1),p(8))',"""event("head",index,p(0),p(1),p(8))
      if p(0)==7 and due[index] then event("tile",due[index],p(14)+256*p(15)) end
      if p(0)==3 and due[index] then event("available",due[index]) end""")
    script=script.replace('function(a)return assert(p(a-0x400000))end',"""function(a)
  if p(0)==3 and a==0x400000+#packet-1 then event("readseal") end
  return assert(p(a-0x400000))
end""")
    return script+"""
emu.addEventCallback(function()if not finish then event("vb") end end,emu.eventType.endFrame)
"""

def aligned(script):
    # Align the first measured packet deadline to the same beam position,
    # independent of the two mandatory warm-up frames. Keep every subsequent
    # wait relative to the preceding measured ACK.
    s=split(script)
    a="if generation>=2 then ready="
    assert s.count(a)==1
    s="local lastBlank=0"+chr(10)+s.replace('then event("vb")','then lastBlank=emu.getState().masterClock;event("vb")')
    s=s.replace(a, a+"(generation==2 and (lastBlank+16000-emu.getState().masterClock) or 0)+")
    return s

def key(scene,k,h,o):
    return f'{scene}-{k}-{h}-{o}'

def ms(t):return round(t/21477.27,4)
def one(job):
    scene,k,hold,extra=job
    label=key(*job)
    path=OUT/'timed'/label
    target=OUT/f'{label}.json'
    if target.exists():return json.loads(target.read_text())
    with patch.multiple(cpu,root=root,scenes=scenes,OUT=OUT,instrument=aligned if scene=="beam" else split):
        name,rows=cpu.test(job,charge_preseal=k.endswith('_spi'))
    assert name==label
    events=[s.split() for s in (path/'events').read_text().splitlines()]
    end=[int(e[1]) for e in events if e[0]=='final']
    assert len(end)==len(rows)+2
    annotate(rows,events,end)
    if scene=='beam':
        anchor=max(int(e[1]) for e in events if e[0]=='vb' and int(e[1])<end[1])+16000
        assert end[1]<anchor+hold*21.47727
        rows[0]['anchor_shift_ms']=ms(anchor-end[1])
        rows[0]['from_anchor_ms']=ms(end[-1]-anchor)
        rows[0]['vb_total']=sum(e[0]=='vb' and anchor<int(e[1])<=end[-1] for e in events)
    target.write_text(json.dumps(rows,indent=2))
    return rows

def annotate(rows,events,end):
    for row,lo,hi in zip(rows,end[1:-1],end[2:],strict=True):
        group=[e for e in events if lo<int(e[1])<=hi]
        seal=next(int(e[1]) for e in group if e[0]=='head' and e[4]=='3')
        due=next(int(e[3]) for e in group if e[0]=='available')
        uploads=[e for e in group if e[0]=='dma' and e[3]!='128']
        display=next(int(e[1]) for e in group if e[0]=='mapbase')
        receipt=max(int(e[1]) for e in group if e[0]=='retire' and e[4]=='7')
        assert receipt<seal<display<hi and due<=seal
        done=[e for e in group if e[0]=='done']
        for a,b in zip(uploads,done,strict=True):
            assert a[3:]==b[3:] and int(b[1])-int(a[1])>=int(a[4])*8
        tiles=[e for e in group if e[0]=='tile']
        returns=[int(e[1]) for e in group if e[0]=='retire' and e[4]=='7']
        row['banks']=[]
        for e,r in zip(tiles,returns,strict=True):
            h,d,n=map(int,(e[1],e[3],e[4]))
            assert r>=h>=d and 0<n<=2048 and n%16==0
            row['banks'].append([n,ms(d-lo),ms(h-d),ms(r-h),ms(r-lo)])
        row['commands']=[]
        for h,r in zip([e for e in group if e[0]=='head'],[e for e in group if e[0]=='retire'],strict=True):
            assert h[3]==r[3]
            row['commands'].append([int(h[4]),int(h[5]),ms(int(h[1])-lo),ms(int(r[1])-int(h[1]))])
        row['pre_bytes']=sum(int(e[4]) for e in uploads if int(e[1])<seal)
        row['display_ms']=ms(display-lo)
        row['receipt_to_display']=ms(display-receipt)
        row['available']=ms(due-lo)
        row['pickup']=ms(seal-due)
        row['dma_complete']=ms(int(done[-1][1])-lo)
        row['first_after']=ms(next(int(e[1]) for e in uploads if int(e[1])>seal)-seal)
        row['to_display']=ms(display-int(done[-1][1]))
        row['final_write']=ms(hi-display)
        read,=[int(e[1]) for e in group if e[0]=='readseal']
        assert seal<read<display
        beam=[int(e[1]) for e in group if e[0]=='vb' and int(e[1])>read]
        assert all(e[2]=='225' for e in group if e[0]=='vb')
        # Count only intervals from ready or last return to intervening
        # VBlank edges. Extra time inside the blank is reported separately.
        busy=wait=0
        cursor=read
        for a,b in zip(uploads,done,strict=True):
            start,stop=int(a[1]),int(b[1])
            if start<read:continue
            wait+=max([t-cursor for t in beam if cursor<t<=start] or [0])
            busy+=stop-start
            cursor=stop
        assert cursor<display
        wait+=max([t-cursor for t in beam if cursor<t<=display] or [0])
        row['read_seal']=ms(read-seal)
        row['wait_vblank']=ms(wait)
        row['dma_time']=ms(busy)
        row['setup_and_gaps']=ms(display-read-wait-busy)
        assert row['setup_and_gaps']>=0
        row['vb_after_read']=len(beam)

if __name__=='__main__':
    keys,tests,phases=sys.argv[1:]
    jobs=[(s,k,*PHASES[int(i,16)]) for i in phases for k in keys.split(',') for s in tests.split(',')]
    with ProcessPoolExecutor(4) as pool:
        for j,r in zip(jobs,pool.map(one,jobs)):
            print('PASS',key(*j),sum(q['vb'] for q in r),round(sum(q['ack'] for q in r),3),flush=True)
