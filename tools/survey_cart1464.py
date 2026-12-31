# SPDX-License-Identifier: MIT
"""Inventory frame-alternating grayscale support. Opcode hits only select smoke tests."""
from prepare_cart1464 import OUT, TARGETS
from spi_fps1463 import boards
from targets_cart1457 import classify,Machine,fat16
from prepare_fps1463 import routes
from nes_library1458 import index
import probe_surom1085 as ref
import json

def survey():
    ref.ROOT=OUT
    scripts=OUT/'tests/nes-functional'
    scripts.mkdir(exist_ok=True,parents=True)
    (scripts/'survey.lua').write_text("""
local out=assert(io.open(@OUT@,'wb'))
local f,mask=0,0
emu.addMemoryCallback(function(a,v) if (a&7)==1 then mask=v end end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function() emu.setInput({start=f>120 and f<750 and f%100<6,a=f>350 and f%44<5,right=f>1120},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 f=f+1
 out:write(string.char(mask))
 if f==2400 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
""")
    report={'plain':[],'grayscale':[],'cadence':[],'traces':{}}
    for k,b in boards().items():
        if k=='chrram-debug':continue
        t=(b/'nes_native_raster181.sv').read_text()
        name='cadence' if k in TARGETS else 'grayscale' if 'copy_gray' in t else 'plain'
        report[name].append(k)
    pending=set(report["plain"])
    src=OUT/"trial/debug/link/src"
    machine=Machine(src,fat16())
    names=routes(src)
    for key,(_,files) in index().items():
        game=files[0]
        raw=game.read_bytes()
        chip=classify(machine,raw[:16],len(raw))
        if not chip:continue
        board=names[chip]
        if board not in pending and not any(bytes.fromhex(op) in raw for op in ('a91f8d0120','a9198d0120')) and key!=0x4be84aa7:continue
        pending.discard(board)
        masks=ref.run_script(f'survey{key:x}',game,'survey',OUT,disable_db=True)
        assert len(masks)==2400
        rendered=[(x&1) if x&8 else None for x in masks]
        n=sum(x==1 for x in rendered)
        longest=run=0
        prev=None
        for x in rendered:
            run=run+1 if x is not None and prev is not None and x!=prev else 0
            longest=max(run,longest)
            prev=x
        report['traces'][f'{key:08x}']=dict(board=board,frames=2400,gray_frames=n,alternating_edges=longest)
        print(game.name,board,n,longest,flush=True)
    assert not pending
    (OUT/'survey.json').write_text(json.dumps(report))
if __name__=='__main__':survey()
