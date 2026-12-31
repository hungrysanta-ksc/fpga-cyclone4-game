# SPDX-License-Identifier: MIT
"""Scan visible layer changes, not the temporary mask written inside NMI."""
from prepare_cart1465 import OUT,sources,BASE,STRICT
from targets_cart1457 import Machine,classify,fat16
from prepare_fps1463 import routes
from nes_library1458 import index
import probe_surom1085 as ref
from concurrent.futures import ThreadPoolExecutor
import json
def analyze(masks):
    longest=gray=run=g=cnt=0
    last=None
    for x in masks:
        if last is not None:
            run=run+1 if bool(last&24)!=bool(x&24) else 0
            g=g+1 if (last&x&8) and (last^x)&1 else 0
            longest=max(longest,run)
            gray=max(gray,g)
        cnt+=x in (2,4,6)
        last=x
    return dict(edges=longest,gray_edges=gray,clipped_off=cnt)
def main():
    ref.ROOT=OUT
    d=OUT/'tests/nes-functional'
    d.mkdir(parents=True,exist_ok=True)
    (d/'scan.lua').write_text("""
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
    src=BASE/'trial/debug/link/src'
    names=routes(src)
    machine=Machine(src,fat16())
    jobs=[]
    for key,(_,files) in index().items():
        game=files[0]
        raw=game.read_bytes()
        chip=classify(machine,raw[:16],len(raw))
        if chip in names:jobs.append((names[chip],f'{key:08x}',game))
    def sample(job):
        k,crc,p=job
        try:
            target=OUT/('sample'+crc+'.trace')
            v=target.read_bytes() if target.exists() else ref.run_script('sample'+crc,p,'scan',OUT,disable_db=True)
            assert len(v)==2400
            return (crc,dict(board=k,**analyze(v)))
        except Exception as e:
            print('FAILED',crc,str(e)[:100],flush=True)
            return (crc,dict(board=k,error=True))
    with ThreadPoolExecutor(3) as pool:
        data={}
        for crc,row in pool.map(sample,sorted(jobs)):
            data[crc]=row
            if row.get('edges',0)>=3 or row.get('gray_edges',0)>=3:print(crc,row,flush=True)
            (OUT/'survey.json').write_text(json.dumps(data))
    print(len(data),len(set(r['board'] for r in data.values())))
if __name__=='__main__':main()
