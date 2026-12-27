# SPDX-License-Identifier: MIT
"""Separate the PC, collector, linked ARM and 65816 evidence for 1426."""
import json
from copy import deepcopy
from unittest.mock import patch
from arm_cart1426 import ARM, BASE
from board_cart1426 import OUT, PRIOR, TRIALS
from slots_cart1426 import CARTS, CRC, rom
from check_tenchi1071 import inspect_plans
from plan_cart1106 import fields, execute, Machine, palette, blocks
from package_cart1425 import simulation
from saiscene_cart1426 import verify_pair, verify_zero_map
from package_boards1362 import inputs
import movie_cart1425 as movie

MODES=('debug','release')
M36=OUT/'traffic'
JH=OUT/'sai/fixed'


def pressure(key):
    game='dx' if key.startswith('dx') else 'astro'
    capture=simulation(M36/f'replay-1426-{key}-vsim.log','CAPTURE pins')
    traffic=simulation(M36/(key+'-vsim.log'),'TRAFFIC')
    assert 'valid=1 errors=0000000 patcherr=00' in capture
    parts=fields(key,OUT=M36,edition=1426)
    hidden=sum(not r>>49 and (r>>36&255) in (0x10,0x14) for r in parts[4])
    assert hidden and len(parts[0])==32*33
    unique=deepcopy(parts)
    # Make all 32 maps different using only palette attributes. Retain
    # their physical tile addresses. This case must still fail closed.
    for g in range(32):
        for col in range(3):
            i=33*g+col
            unique[0][i]=(unique[0][i]&0x3fff)|(((g>>(2*col))&3)<<14)
    pin=(M36/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pin.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    before,after={},{}
    cfg=dict(CARTS=CARTS,GAMES={key:('m36',CRC[game])})
    for mode in MODES:
        hook=inspect_plans({key:pixels},rom(game).read_bytes()[16+524288:],explicit_alt=True)
        old=before[mode]=execute(BASE,mode,key,parts,**cfg)
        assert not old['valid'] and old['error']==5 and not old['plans'],old
        new=after[mode]=execute(ARM,mode,key,parts,inspect_frame=hook,**cfg)
        assert new['valid'] and new['groups']<=31 and new['reconstructed_pixels']==57344 and not new['reconstructed_mismatches'],new
        bad=execute(ARM,mode,key,unique,**cfg)
        assert not bad['valid'] and bad['error']==5 and not bad['plans'],bad
    print(key,hidden,after['debug'],flush=True)
    return dict(capture=capture,traffic=traffic,hidden=hidden,before=before,after=after,distinct_rejected=True)


def isolate():
    # Diagnostic control only. Alter just the SEAL mask byte presented to
    # the old sink so that no change in DMA size, tile or map can explain it.
    stream=[blocks(fields(k,OUT=JH,edition=1426),generation=i)
            for i,k in enumerate(['sai59','sai899','sai59'],1)]
    for mode in MODES:
        layout=Machine(ARM/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
        for mask in (26,24,30):
            def instrument(src):
                return src.replace('reads=0;index=index+1',
                    f'if p(0)==3 then assert(p(34)==26);packet=packet:sub(1,34)..string.char({mask})..packet:sub(36) end;reads=0;index=index+1')
            try:
                movie.run(ARM,mode,stream,layout,OUT/f'prior-mask/{mode}/{mask}',board=194,
                          sink=PRIOR/'sai/phase02/jh/sink-program.hex',instrument=instrument)
            except AssertionError as error:
                assert mask==26 and 'op 3 status e0' in str(error),error
            else:
                assert mask!=26
    return {'prior_18':'pass','prior_1e':'pass','prior_1a':'SEAL e0'}


def probe(arm, mode, stream, layout, folder, *, wire=False, **kw):
    def instrument(lua):
        if wire:
            # Lower bound only. Serialize E1 packets (including opcode and
            # CRC) at 5.25 MHz, up to four credits, no overlap across SEAL.
            lua=lua.replace('local finish,packet', '''
local lengths=assert(io.open(BASE.."/packets","r"))
local latency,last,retired,arrive={},{},{},{}
while true do
  local h,d=lengths:read("*l","*l")
  if not h then break end
  latency[#latency+1]=math.ceil((#h/2+3)*8*21.47727/5.25)
  last[#latency]=h:sub(1,2)=="03"
end
lengths:close()
local base=1
local finish,packet''')
            lua=lua.replace('if emu.getState().masterClock<ready', '''
    local n=index+1
    if not packet and not arrive[n] then
      local t=emu.getState().masterClock
      if n==base then t=retired[n-1] or t
      else t=math.max(arrive[n-1],n>=base+4 and retired[n-4] or 0) end
      arrive[n]=t+latency[n]
      ready=arrive[n]
    end
    if emu.getState().masterClock<ready''')
            lua=lua.replace('event("retire",index','''retired[index]=emu.getState().masterClock
  if last[index] then base=index+1 end
  event("retire",index''')
        return lua+"""
cb(w,0x2107,0x2107,function(a,v) event("page",v) end)
cb(w,0x2100,0x2100,function(a,v) event("bright",v) end)
cb(w,0x420b,0x420c,function(a,v) event("dma",a,v) end)
"""
    from consumer_galaga1310 import run
    return run(arm, mode, stream, layout, folder, instrument=instrument, **kw)


def reverse_jump(board):
    # An instantaneous jump from play back to the boot logo, without
    # resetting either side. Record page selection separately from ACK.
    keys=['sai59','sai899','sai1200','sai59']
    stream=[blocks(fields(k,OUT=JH,edition=1426),generation=i) for i,k in enumerate(keys,1)]
    results={}
    for wire in (False,True):
        runs=[]
        for mode in MODES:
            layout=Machine(ARM/mode/'link/src',palette(),
                           buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
            folder=OUT/'reverse'/str(int(wire))/mode
            probe(ARM,mode,stream,layout,folder,wire=wire,board=0xc2,sink=board/'sink-program.hex')
            events=[s.split() for s in (folder/'events').read_text().splitlines()]
            page=[int(s[2]) for s in events if s[0]=='page'][1:]
            ack=[int(s[2]) for s in events if s[0]=='final']
            assert [int(s[3]) for s in events if s[0]=='final']==[1,2,3,4]
            assert len(page)==4 and all(225<=l<=261 for l in page)
            runs.append(dict(page=page,ack=ack,late_ack=[i for i,l in enumerate(ack,1) if not 225<=l<=261]))
        assert runs[0]==runs[1]
        results['wire_minimum' if wire else 'instant']=runs[0]
    return results


def verify():
    boards={k:OUT/v[1]/k for k,v in TRIALS.items()}
    prev=inputs(JH/'jh')
    final=inputs(boards['jh'])
    assert prev.keys()==final.keys()
    assert {n for n in prev if prev[n]!=final[n]} <= {'sink-program.hex'}
    assert final['sink-program.hex']==inputs(boards['m36'])['sink-program.hex']
    assert inputs(M36/'m36')==inputs(boards['m36'])
    tests={}
    tests['sai']={k:verify_pair(k,'fixed',ARM) for k in ('boot','start')}
    tests['sai']['independent']=verify_zero_map(ARM)
    tests['sai']['mask_control']=isolate()
    tests['wait']=[simulation(OUT/f'armtriage/delay{n}-vsim.log','PASS M36') for n in (1,0)]
    for key in ('slota','dx1200'):
        source=OUT/'slots' if key=='slota' else PRIOR/'intro/overlay'
        assert (source/(key+'-pins.txt')).read_bytes()==(M36/(key+'-pins.txt')).read_bytes()
        tests[key]=simulation(M36/(key+'-vsim.log'),'TRAFFIC')
    for key in ('resumea74','dx1298'):
        tests[key]=pressure(key)
    with patch.multiple(movie,ARM=ARM,run=probe):
        for game,source,scene,chip,board in [
            ('sai',JH,['sai59','sai899','sai1200'],0xc2,'jh'),
            ('sai_loop',JH,['sai59','sai899','sai59'],0xc2,'jh'),
            ('spartan',JH,['spartan1200']*3,0xc3,'jh'),
            ('astro',M36,['slota','resumea74','slota','resumea74'],0x7c,'m36'),
            ('dx',M36,['dx1200','dx1298','dx1200','dx1298'],0x7c,'m36')]:
            tests[game+'_sink']=movie.consume(source,1426,scene,boards[board],chip,OUT/'final'/game)
            print(game,tests[game+'_sink']['debug'],flush=True)
    tests['reverse_jump']=reverse_jump(boards['jh'])
    print(tests['reverse_jump'])
    (OUT/'replay.json').write_text(json.dumps(tests,indent=2))


if __name__=='__main__':
    verify()
