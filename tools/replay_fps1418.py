# SPDX-License-Identifier: MIT
"""Link ARM packet spacing, four receipts and a tile return barrier to the SNES."""
from prepare_fps1418 import OUT,BASE,RTL,TREE
from verify_fps1417 import scenes,instrument
from stream_fps1417 import Trial,layout
from wire_galaga1304 import REGS
import consumer_galaga1310 as cpu
from unittest.mock import patch
from concurrent.futures import ProcessPoolExecutor
import sys,json

def root(k):
    return BASE if k=='credit' else OUT/k

def test(job,*,charge_preseal=False):
    name,k,hold,overhead=job
    key=f'{name}-{k}-{hold}-{overhead}'
    folder=OUT/'timed'/key
    build=root(k)
    wire=[];kinds=[]
    class Logged(Trial):
        sending=False
        def transfer(self,u,pc,size,user):
            op=u.mem_read(u.reg_read(REGS[1]),1)[0]
            n=u.reg_read(REGS[3])
            if op==225:
                kinds.append(u.mem_read(u.reg_read(REGS[1])+1,1)[0])
                self.sending=kinds[-1]!=3
            # Optional stress case. Charge the actual input transactions
            # between BEGIN and SEAL without reducing the next setup hold.
            if 0xe0<=op<=0xe9 or (charge_preseal and self.sending and 0xd0<=op<=0xd2):
                wire.append((op,n))
            super().transfer(u,pc,size,user)
    def inject(src):
        # The first two generations warm the banks. Model input/plan delay to
        # BEGIN separately. E0/E8 counts come from the transaction-based peer.
        ticks=[];cost=0
        for op,n in wire:
            cost+=n*8/5.25+overhead
            if op==225:
                ticks.append(str(round(cost*21.47727)))
                cost=0
        assert len(ticks)==len(kinds)
        script=instrument(src)
        script='local times={'+','.join(ticks)+'}\nlocal due,lastTile,lastRetire={},0,{}\n'+script
        script=script.replace('    if not packet then','''    if generation and generation>=2 and not packet then
      local i=index+1
      if not due[i] then
        local dep=math.max(ready,due[i-1] or 0,lastRetire[i-4] or 0)
        due[i]=dep+assert(times[i])
      end
      if emu.getState().masterClock<due[i] then return 0 end
    end
    if not packet then''')
        # A second tile packet cannot precede the receipt of the previous one.
        script=script.replace(
           'due[i]=dep+assert(times[i])','''if kinds[i]==7 then dep=math.max(dep,lastTile) end
        due[i]=dep+assert(times[i])''')
        script=script.replace('  event("retire",','''  lastRetire[index]=emu.getState().masterClock
  if p(0)==7 then lastTile=lastRetire[index] end
  event("retire",''')
        return 'local kinds={'+','.join(str(v) for v in kinds)+'}\n'+script+"""
cb(w,0x2107,0x2107,function(a,v) event('mapbase',v) end)
cb(w,0x2100,0x2100,function(a,v) event('brightness',v) end)
"""
    with patch.object(cpu,'Trial',Logged):
        rows=cpu.run(build,'debug',scenes(name),layout(build,'debug'),folder,hold,
            board=164,sink=RTL/TREE/'sink-program.hex',instrument=inject)
    events=[r.split() for r in (folder/'events').read_text().splitlines()]
    heads=[int(e[1]) for e in events if e[0]=='head']
    retires=[int(e[1]) for e in events if e[0]=='retire']
    assert len(heads)==len(retires)==len(kinds)
    assert all(t>=ret for t,ret in zip(heads[4:],retires))
    results=[]
    def ms(c):return round(c/21477.27,4)
    for i in range(2,len(rows)):
        a,b=rows[i-1]['final'],rows[i]['final']
        interval=[q for q in events if a<int(q[1])<=b]
        tiles=[int(q[1]) for q in interval if q[0]=='retire' and q[4]=='7']
        dma=[list(map(int,q[1:])) for q in interval if q[0]=='dma' and q[3]!='128']
        seal=next(int(q[1]) for q in interval if q[0]=='head' and q[4]=='3')
        display=[q for q in interval if q[0]=='mapbase']
        assert len(display)==1 and tiles and dma and dma[-1][0]<int(display[0][1])<b
        results.append(dict(vb=round((b-a)/357366),ack=ms(b-a),tile_first=ms(tiles[0]-a),
            tile_last=ms(tiles[-1]-a),seal=ms(seal-a),dma_start=ms(dma[0][0]-a),
            vram=sum(n for _,_,p,n in dma if p==24),remaining=sum(n for t,_,_,n in dma if t>=seal),
            after_seal=ms(b-seal),line=[int(q[2]) for q in display],ack_line=rows[i]['line']))
    return key,results

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        for k in sys.argv[1:]:
            data=dict(pool.map(test,[(scene,k,hold,overhead) for scene in ('entry','wipe','eight','walk','late')
                        for hold,overhead in ((4000,4),(9000,8),(13000,12),(17000,16))]))
            (OUT/('timed-'+k+'.json')).write_text(json.dumps(data,indent=2))
            print('PASS',k,flush=True)
