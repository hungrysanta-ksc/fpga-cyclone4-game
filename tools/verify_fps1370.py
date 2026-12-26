# SPDX-License-Identifier: MIT
"""Same requests and input. Distinguish saturated RTL from replayed ARM service."""
from measure_fps1370 import *
from package_boards1317 import paths

def verify(root,arm):
    data=dict(fit_paths=paths(root/'fit'),control_paths=paths(REF/'fit'),samples={},
              model='NTSC grant trace repeated, 22 MHz, cold CHR reads, 2 clocks/instruction, 45.3 + 3.04762 us/B SPI, synthetic credits. No physical FPS.')
    for key in ('u3030','u1470'):
        src=root/'wide1'
        item=data['samples'][key]=dict(phases={},pixels={})
        for mode in ('debug','release'):
            r=reconstruct(key,arm,mode,src)
            item['pixels'][mode]={k:r[k] for k in ('reconstructed_pixels','reconstructed_mismatches')}
        for phase in ('1','2'):
            ref,cur=[root/(p+phase) for p in ('baseline','wide')]
            a,b=[schedule(folder,key) for folder in (ref,cur)]
            assert a[0]['active']==0 and b[0]['active']>0
            out=item['phases'][phase]=dict(before=a[0],after=b[0],pins=compare_pins(ref/(key+'-pins.txt'),cur/(key+'-pins.txt')))
            for mode in ('debug','release'):
                old=trial(BASE,mode,src,key,a[1])
                wide=trial(arm,mode,src,key,b[1])
                for k in ('output','rom','ram'):assert old[k]==wide[k]
                for k in ('grant_wait_ms','e8','busy_e8','e9_to_seal_ms'):assert wide[k]<old[k]
                out[mode]=dict(before=old,after=wide)
                if mode=='debug':
                    slow=trial(BASE,mode,src,key,a[1],slow=2338)
                    assert slow['output']==old['output'] and slow['busy_e8']<old['busy_e8']
                    out[mode]['throttled']=slow
                    pairs=[]
                    for offset in (PERIOD//4,PERIOD//2,3*PERIOD//4):
                        x=trial(BASE,mode,src,key,a[1],offset=offset)
                        y=trial(arm,mode,src,key,b[1],offset=offset)
                        assert x['output']==y['output']==old['output']
                        assert x['e9_to_seal_ms']>y['e9_to_seal_ms'] and x['busy_e8']>y['busy_e8']
                        pairs.append([offset,x['e9_to_seal_ms'],y['e9_to_seal_ms']])
                    out[mode]['offset_before_after_ms']=pairs
                print(key,phase,mode,old['e9_to_seal_ms'],wide['e9_to_seal_ms'],flush=True)
    (root/'service.json').write_text(json.dumps(data,indent=2))
if __name__=='__main__':verify(OUT/sys.argv[1],OUT/sys.argv[2])
