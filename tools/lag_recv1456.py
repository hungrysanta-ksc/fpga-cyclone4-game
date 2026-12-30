# SPDX-License-Identifier: MIT
"""LAG battle slot 1a, digital receiver regressions under one HDMA count loss.

Replay both linked ARM builds, then the packed SNES firmware in Mesen. Alter
a single DMA counter read on the selected channel via a bus callback. WRAM,
SEAL and ACK are unmodified. Report simulation effects only. Commands from
the Git root (final directory must be fresh):

    python -B -u tools/lag_recv1456.py 1456 final

Revalidate all prior raw traces when the new ARM emits a byte-identical
stream and receiver ROMs are unchanged:

    python -B -u tools/lag_recv1456.py 1456 final --bind coverage

An optional list of tests follows the trial name. dual_129_2 suppresses
CH1's counter for the y129 entry. 16 suppresses CH4 and 18 suppresses
both. old/dual hold the screen for two scans. olds/duals immediately
admit subsequent input, with a per-frame trace of $2180 MDMA activity.
"""
from hashlib import sha256
from struct import unpack,unpack_from
from unittest.mock import patch
import sys,json

import receiver_hit1453 as rx
import replay_cart1446 as bench
from lagfight1455 import ROOT as SOURCE, COUNT
from prepare_lag1447 import DEST

OUT=SOURCE.parents[1]/'nes-window1456/receiver'
OLD=DEST/'sink-program.hex'
NEW=OUT.parent/'hdma/lag/sink-program.hex'
BASE=rx.lua


def inputs(arm):
    with patch.object(bench,'OUT',SOURCE):
        frames=[bench.frame(f'lag{i:02d}') for i in range(COUNT)]
    assert len({p[1] for p in frames})==1
    play=rx.cpu.play
    def board(m,board,frames,unchanged,**kwargs):
        return play(m,0xc7,frames,unchanged,**kwargs)
    with patch.object(rx.cpu,'play',board):
        feed,output,digest=rx.stream(arm,'release',frames)
        assert rx.stream(arm,'debug',frames)==(feed,output,digest)
    lut=unpack('<64H',rx.cpu.video.palette())
    rgb=[bytes((c<<3)|(c>>2) for c in ((word>>shift)&31 for shift in (0,5,10))) for word in lut]
    wanted=[b''.join(rgb[x] for x in f[2]) for f in frames]
    return feed,output,digest,wanted


def rows(scroll):
    y=0
    for i in range(0,len(scroll),5):
        if not scroll[i]:break
        n,h,v=unpack_from('<BHH',scroll,i)
        assert 0<n<128
        yield i,y,n,h,v
        y+=n
    assert y==224


def lua(path,test):
    channels,mask,cut,offset,stream=test
    src=BASE(path,False)
    extra="""
local mask,cut,offset,channels=%d,%d,%d,%d
local active=0
local regs={}
local seen=0
local function watch(a,v)
 regs[a]=v
end
emu.addMemoryCallback(watch,emu.callbackType.write,0x4310,0x437f)
emu.addMemoryCallback(function(a,v)
 active=v
 record(emu.getState(),'enable',v)
end,emu.callbackType.write,0x420c)
local function reload(a,v)
 if shown then
  local st=emu.getState()
  if st['ppu.scanline']==cut-1 then
   local index=seen%%channels
   local bit=index==0 and 2 or 16
   seen=seen+1
   assert(a==0x7f6500+0x8000*((gen-1)&1)+offset and v>0)
   if (mask&bit)~=0 then
    record(st,'drop',bit)
    return 0
   end
   record(st,'keep',bit)
  end
 end
end
for b=0,1 do
 local a=0x7f6500+b*0x8000+offset
 emu.addMemoryCallback(reload,emu.callbackType.read,a,a)
end
""" % (mask,cut,offset,channels)
    src=src.replace('local function receipt(status)',extra+'local function receipt(status)')
    src=src.replace("record(st,'show',gen)","""record(st,'show',gen)
  record(st,'showline',st['ppu.scanline'])
  seen=0
  record(st,'mask',active)
  for _,c in ipairs({1,4}) do
   local base=0x4300+16*c
   if active&(1<<c)~=0 then
    for i,v in ipairs({3,13,0,0x65+bank*128,127}) do
     assert(regs[base+i-1]==v,'unexpected scroll channel setup '..c..' at '..i)
    end
   end
  end
  assert(active==(channels==1 and 2 or 18),'unexpected mask '..active)""")
    if stream:
        src=src.replace("if #queue>0 or finished or shown then","if #queue>0 or finished then")
        src=src.replace("if finished then log:close()", "if finished and not shown then log:close()")
        src=src.replace("shown=st.frameCount","assert(not shown,'display overlap');shown=st.frameCount")
        src=src.replace("if shown and st.frameCount>shown then","if shown and st.frameCount>=shown then")
        src=src.replace("if v==1 and (port==24", """if shown and v==1 and port==128 then
  local st=emu.getState()
  record(st,'wrport',st['ppu.scanline']*65536+n)
 end
 if v==1 and (port==24""")
    return src


def verify(path,variant,program,feed,output,digest,test,poses):
    channels,mask,cut,_,stream=test
    shows=[]
    active_mdma=[]
    showlines=[]
    counters=[]
    acks=[]
    regs=[]
    enables=[]
    writes=[]
    for line in (path/'events.csv').read_text().splitlines():
        tick,key,val=line.split(',')
        if key=='ack':
            acks.append(bytes.fromhex(val))
            assert acks[-1][0] in (0,1)
        elif key=='showline':showlines.append(int(val))
        elif key=='wrport':
            if int(val)//65536 in range(1,225):active_mdma.append(int(val)%65536)
        elif key=='enable':enables.append([int(tick),int(val)])
        elif key=='show':
            assert int(val)==len(regs)+1
            shows.append(int(tick))
            counters.append([])
            regs.append([])
        elif key in ('drop','keep'):counters[-1].append((key,int(val)))
        elif key.startswith('reg'):
            regs[-1].append((int(val)//256,int(key[-1]),int(val)%256))
            writes.append(int(tick))
    assert len(acks)==len(feed.splitlines())
    active=[2,16][:channels]
    wanted=[('drop' if mask&bit else 'keep',bit) for bit in active]*(1 if stream else 2)
    errs=[]
    crcs=[]
    for g,((page,scroll,oam),actual,reads) in enumerate(zip(output,regs,counters,strict=True),1):
        def data(ext):return (path/f'{g}.{ext}').read_bytes()
        assert data('vram')==data('wram')==page
        if g>1:assert data('peer')==output[g-2][0]
        assert data('scroll')[:len(scroll)]==scroll
        assert data('oam')==oam
        assert reads==wanted,(g,reads,wanted)
        expected=[]
        for i,y,n,h,v in rows(scroll):
            for bit in active:
                if y>=cut and mask&bit:continue
                expected.extend((y,k//2,v) for k,v in enumerate(scroll[i+1:i+5]))
        assert actual==expected*(1 if stream else 2),(g,len(actual),len(expected)*2,actual[-8:])
        image=data('rgb')[7*768:231*768]
        ref=poses[g-1]
        assert len(image)==len(ref)==256*224*3
        errs.append(sum(image[k:k+3]!=ref[k:k+3] for k in range(0,len(ref),3)))
        crcs.append(sha256(image).hexdigest())
    assert mask==sum(active) or not any(errs),errs
    if mask==sum(active) and cut==129:assert min(errs)>0,errs
    assert len(shows)==len(showlines)==len(poses)
    if stream:assert active_mdma
    return dict(show_ticks=shows,show_lines=showlines,stream=stream,visible_wram_dma=active_mdma,program=sha256(program).hexdigest(),feed=sha256(feed).hexdigest(),pixels_cgram=digest,
                packets=len(acks),enable_masks=sorted({e[1] for e in enables}),reload_line=cut,
                missed_mask=mask,interruptions=sum(k=='drop' for row in counters for k,v in row),
                writes=len(writes),pixels_checked=len(poses)*256*224,errors=errs,rgb_sha256=crcs)


def run(edition,name,variants,bind=None):
    assert name.isalnum()
    arm=OUT.parents[1]/f'nes-window{edition}/candidate'
    feed,output,digest,wanted=inputs(arm)
    tables=[list(rows(scroll)) for page,scroll,oam in output]
    assert all(table==tables[0] for table in tables)
    offsets={y:i for i,y,*rest in tables[0]}
    path=OUT/name
    path.mkdir(parents=True)
    results={}
    for case in variants:
        version,cut,mask=case.split('_')
        stream=version.endswith('s')
        channels={'old':1,'dual':2}[version.removesuffix('s')]
        cut,mask=int(cut),int(mask)
        profile=channels,mask,cut,offsets[cut],stream
        with patch.object(rx,'lua',lua),patch.object(rx.c,'PROGRAM',OLD if channels==1 else NEW),patch.object(rx,'verify',verify):
            if bind:
                source=OUT/bind/case
                rom=bytearray((rx.c.CLIENT/'sink165.sfc').read_bytes())
                prog=bytes.fromhex(rx.c.PROGRAM.read_text())
                rom[:len(prog)]=prog
                assert (source/'client.sfc').read_bytes()==rom
                assert (source/'run.lua').read_bytes()==lua(source,profile).encode()
                assert (source/'feed.txt').read_bytes()==feed
                result=verify(source,case,prog,feed,output,digest,profile,wanted)
            else:
                result=rx.invoke(path/case,case,feed,output,digest,profile,wanted)
        results[case]=result
        print(case,result['errors'],result['writes'],result['interruptions'],result['show_lines'],sum(result['visible_wram_dma']),flush=True)
        (path/'result.json').write_text(json.dumps(results,indent=2)+'\n')


DEFAULT=('old_129_0','old_129_2','old_34_2','old_73_2',
         'dual_129_0','dual_129_2','dual_129_16','dual_129_18',
         'dual_34_2','dual_34_18','dual_73_2','dual_73_18',
         'olds_129_0','duals_129_0','duals_129_2')


def report(name):
    path=OUT/name
    tests=json.loads((path/'result.json').read_bytes())
    assert set(tests)==set(DEFAULT)
    for attr in ('pixels_cgram','feed','packets','pixels_checked'):
        assert len({row[attr] for row in tests.values()})==1
    assert tests['old_129_0']['pixels_checked']==401408
    for y in (34,73,129):
        assert tests[f'old_{y}_2']['rgb_sha256']==tests[f'dual_{y}_18']['rgb_sha256']
        assert min(tests[f'old_{y}_2']['errors'])>0
    for p in ('old','dual'):
        assert tests[f'{p}_129_0']['rgb_sha256']==tests[f'{p}s_129_0']['rgb_sha256']
    rows={}
    for label,d in tests.items():
        v='olds_129_0' if d['stream'] else 'old_129_0'
        delta=[t-u for t,u in zip(d['show_ticks'],tests[v]['show_ticks'],strict=True)]
        assert max(map(abs,delta))<1364*262//2
        rows[label]=dict(writes=d['writes'],dropped_reads=d['interruptions'],
                         mismatch_min=min(d['errors']),mismatch_max=max(d['errors']),
                         wram_starts_visible=len(d['visible_wram_dma']),
                         wram_bytes_started_visible=sum(d['visible_wram_dma']),
                         display_ack_min_line=min(d['show_lines']),display_ack_max_line=max(d['show_lines']),
                         final_ack_delta_master=delta[-1])
    common=tests['dual_129_0']
    summary=dict(program=common['program'],previous=tests['old_129_0']['program'],
                 feed=common['feed'],packets=common['packets'],pixels=common['pixels_checked'],
                 digest=common['pixels_cgram'],rows=rows,
                 scope='Mesen SNES E1 receiver MMIO with simulated per-reader line-count faults. No physical timing claim.')
    (path/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    return summary


if __name__=='__main__':
    edition,name,args=int(sys.argv[1]),sys.argv[2],sys.argv[3:]
    bind=None
    if args and args[0]=='--bind':
        assert len(args)==2 and args[1].isalnum()
        bind=args[1]
        args=[]
    run(edition,name,args or DEFAULT,bind)
    if not args:
        summary=report(name)
        if bind:
            assert json.loads((OUT/bind/'summary.json').read_bytes())==summary
            summary.update(verified_arm=edition,reused_identical_feed_from=bind)
            (OUT/name/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
