"""Check game register use and observed RAM pages, without a cartridge database."""
from play_cart1136 import *
import json

def observe(key,path):
    tmp=OUT/'banks'
    script(tmp,'dqk' if key in ('dqk','k12','tenchi') else 'herc',9999,True)
    root=tmp/'tests/nes-functional'
    actions=(root/'play1102.lua').read_text().split('end,emu.eventType.inputPolled)')[0].rsplit('emu.addEventCallback(function()',1)[1]
    lua=(ROOT/'tests/nes-functional/banks1085.lua').read_text()
    lua=lua[:lua.index('  emu.setInput')]+actions+lua[lua.index('end,emu.eventType.inputPolled)'):]
    (root/'banks.lua').write_text(lua.replace('3600','5000').replace('emu.getState().masterClock','frame'))
    log=ref.run_script(key+'-mapping',path,'banks',tmp,disable_db=True).decode().splitlines()
    assert log[-1]=='END 5000'
    pages={i:set() for i in (1,2,3,4)}
    regs={}
    partial=count=0
    for line in log[:-1]:
        kind,a,v,_=(int(n,16) for n in line.split())
        if kind in pages:pages[kind].add(v//8192)
        if kind!=0:continue
        if a<0x6000:
            if a in (0x5100,0x5101,0x5104,0x5105,0x5113,0x5130,0x5204):
                regs.setdefault(hex(a),set()).add(v)
        elif a>=0x8000 and key in ('herc','ff12','dqj'):
            if v>=128:partial=count=0
            else:
                partial|=(v&1)<<count
                count+=1
                if count==5:
                    regs.setdefault(hex(a&0xe000),set()).add(partial)
                    partial=count=0
    return dict(crc32=f'{crc32(path.read_bytes()):08x}',prg_pages=sorted(pages[1]),save_pages=sorted(pages[4]),
                chr_ram_pages=sorted(pages[3]),regs={n:sorted(v) for n,v in regs.items()})

if __name__=='__main__':
    targets={k:rom(k) for k in ('herc','dqk')}
    controls={0x9ac62bb9:'k12',0xf0bb7202:'tenchi',0x6f8906ad:'ff12',0xa1489f3e:'dqj'}
    for f in (Path.home()/'Downloads/test').glob('*.nes'):
        k=controls.get(crc32(f.read_bytes()))
        if k:targets[k]=f
    assert len(targets)==6,targets
    result={}
    for k,f in targets.items():
        result[k]=observe(k,f)
        (OUT/'mapping.json').write_text(json.dumps(result,indent=2))
        print(k,result[k]['regs'],flush=True)
