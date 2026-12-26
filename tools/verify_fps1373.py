# SPDX-License-Identifier: MIT
"""Three-generation replay. Real ARM and 65816, not wall-clock or SD timing."""
from verify_fps1371 import *
from prepare_fps1373 import OUT,BASE
def part(key):
 return fields(key,OUT=SRC if int(key[1:])>1000 else OUT/'trial01/wide1',edition=1117)

import consumer_fps1371 as cpu
import capture_fps1373 as near,capture_fps1370 as far
from measure_fps1370 import execute,inspect_plans,rom,GAMES,CARTS
from prepare_fps1373 import RTL as PREVIOUS
cases={'entry':(['u844','u844','u849'],[255,0,255]),
       'exit':(['u844','u849','u854'],[255,255,0]),
       'held':(['u849','u854','u858'],[255,0,0]),
       'moving':(['u1455','u1455','u1470'],[255,0,0x66]),
       'late':(['u2970','u2985','u3000'],[255,0,0])}
def pattern(k):
    return (far if int(k[1:])>1000 else near).state(k)[784:4880]

def make(keys,masks):
    seq=[]
    for i,(k,mask) in enumerate(zip(keys,masks,strict=True)):
        if i:
            a,b=pattern(keys[i-1]),pattern(k)
            assert all(x==y or mask&(1<<(j//1024)) for j,(x,y) in enumerate(zip(a,b)))
        q=list(blocks(part(k),generation=i+1))
        h=bytearray(q[0])
        v=int.from_bytes(h[4:12],'big')
        assert not v&0xff8
        h[4:12]=(v | (int(not mask)<<3) | ((255^mask)<<4)).to_bytes(8,'big')
        q[0]=bytes(h)
        seq.append(q)
    return seq

def pixel(root,k,mode):
    src=SRC if int(k[1:])>1000 else OUT/'trial01/wide1'
    pixels=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,(src/(k+'-pins.txt')).read_bytes().splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    image=bytearray(rom('kuro').read_bytes()[16+2**19:]*2)
    image[:4096]=pattern(k)
    r=execute(root,mode,'kuro',part(k),CARTS=CARTS,GAMES=GAMES,inspect_frame=inspect_plans({'kuro':pixels},image,explicit_alt=True))
    assert r['valid'] and r['reconstructed_pixels']==57344 and r['reconstructed_mismatches']==0,r
    return r

def measure(root):
    report={}
    assert (PREVIOUS/'fit/inputs/sink-program.hex').read_bytes()==(cpu.RTL/cpu.TREE/'sink-program.hex').read_bytes()==(OUT/'fit01'/cpu.TREE/'sink-program.hex').read_bytes()
    for label,(keys,masks) in cases.items():
        for delay in (0,8000):
            pair=report[label+str(delay)]={}
            for name,fw in [('before',BASE),('after',root)]:
                folder=root/'delayed'/(label+str(delay))/name
                dirty=masks if name=='after' else [255 if m else 0 for m in masks]
                cpu.source=lambda seq:make(seq,dirty)
                r=pair[name]=cpu.measure(fw,folder,keys,delay)
                lines=[s.split() for s in (folder/'events').read_text().splitlines()]
                seal=next(int(p[1]) for p in lines if p[0]=='head' and p[4]=='3' and p[-1]=='3')
                times=[int(p[1]) for p in lines if p[0]=='dma' and int(p[1])>seal and p[3] in ('24','34','4')]
                if times:
                    r['seal_to_first_ppu_dma_ms']=round((times[0]-seal)/21477.27,4)
                    r['dma_span_ms']=round((times[-1]-times[0])/21477.27,4)
            print(label,delay,[(i['dma_bytes'],i['seal_to_ack_ms'],i['ack_interval_ms']) for i in pair.values()],flush=True)
            (root/'dma.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':
    root=OUT/sys.argv[1]
    if 'dma' in sys.argv:measure(root)
    if 'pixels' in sys.argv:
        for mode in ('debug','release'):
            data={k:pixel(root,k,mode) for k in sorted(set(k for keys,_ in cases.values() for k in keys))}
            (root/('pixels-'+mode+'.json')).write_text(json.dumps(data,indent=2))
            print(mode,len(data))
