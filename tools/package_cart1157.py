"""Check m5z service capacity, cold replay and both final firmware images."""
from prepare_cart1154 import OUT as REF
from test_cart1154 import scene,SAMPLES,SAVE,pad
from prepare_cart1157 import OUT,PRIOR,ARGS,CARTS,GAMES,rom
from package_cart1104 import passed
from package_cart1148 import verify_boards
from compare_cart120 import render
from verify_cart1151 import regression
from pathlib import Path
import re

def picture(key,*,blank_chr=False):
    live=key=='zrev'+str(SAVE)
    root=OUT if live else REF
    if live:
        from demand_cart1157 import compare_pins
        compare_pins(OUT)
    pattern=rom('zrev').read_bytes()[16+524288:]
    return render(root,key,1157 if live else 1154,OUT,CARTS,GAMES['zrev'],bytes(len(pattern)) if blank_chr else pattern)

def check_addresses():
    # The shared 512 KiB replay harness clears bit 19 on the service
    # branch. Prove equivalence for all physical outputs of cart_nrom.
    n=0
    for base,size in [(0,0x80000),(0x380000,2048),(0x3c0000,8192),(0x3fffff,1)]:
        for a in range(base,base+size):
            replay=a & ~(1<<19)
            for key in (a,replay):
                assert (key<0x100000)==(base==0)
                assert (key & 0x240000 == 0x200000)==(base==0x380000)
                if base==0:assert key==a
            n+=1
    return n

def evidence():
    def files(root):return {f.relative_to(root):f.read_bytes() for f in root.rglob('*') if f.is_file()}
    old,new=files(PRIOR/'m5z'),files(OUT/'m5z')
    assert old.keys()==new.keys()
    changed=sorted(str(k) for k in old if old[k]!=new[k])
    assert changed==sorted(['nes_native_arbiter165.sv','nes_rom_service.sv',str(Path('rtl/nes.v'))])
    from bus_cart1156 import slot_arm
    from decode_cart1155 import decode
    data=decode((Path.home()/'Downloads/nes-frame-debug1156.bin').read_bytes())
    assert (data['generation'],data['frames'],data['failed'])==(2200,2198,0)
    verified={m:slot_arm(OUT,m) for m in ('debug','release')}
    assert len(set(verified.values()))==1
    checks={}
    for suffix in ('','-phase2'):
        name='edge-nes-cart1157'+suffix
        checks[name]=passed(name,'PASS background ROM deadline matrix',OUT)
        assert 'PASS STOP on new page' in (OUT/(name+'-vsim.log')).read_text(errors='replace')
    assert (OUT/'zrev50-gameplay.bin').read_bytes()==(PRIOR/'zrev50-gameplay.bin').read_bytes()
    service={}
    for case in ('prior','prior2','.','phase2'):
        assert files(OUT/case/'m5z')==(old if case.startswith('prior') else new)
        log=(OUT/case/'zrev50-vsim.log').read_text(errors='replace')
        assert '# Errors: 0,' in log and '** Fatal' not in log
        line=next(l for l in log.splitlines() if l.startswith('# FILL '))
        service[case]=dict((a,int(b)) for a,b in re.findall(r'(\w+)=(\d+)',line))
        from demand_cart1157 import compare_pins
        service[case].update(compare_pins(OUT/case))
    assert not service['prior']['visible'] and not service['prior2']['visible']
    for case in ('.','phase2'):
        assert service[case]['visible'] and service[case]['replies']>service['prior2' if case=='phase2' else 'prior']['replies']
    assert len({v['clocks'] for v in service.values()})==1
    assert all(v['grants']==v['replies'] for v in service.values())
    assert service['.']['batches'] and service['phase2']['batches']
    return dict(address_cases=check_addresses(),linked_slot=verified,changed=changed,edge=checks,debug1156=data,service=service,
        scope='Repeated linked ARM cold plans, real tile reader and CPU/PPU, always-ready output. Not end-to-end FPS.',
        epoch=passed('limit','PASS epoch boundary and reset',OUT),
        boot=passed('boot-nes-cart1157','PASS 1157 debug and fast boot',OUT),
        admission=passed('admit-nes-cart1157','PASS 1157 live capture and retirement',OUT),
        reused_1154_raster=[i for i in SAMPLES if i!=SAVE],legacy_matches=regression(OUT))
if __name__=='__main__':
    from shutil import copyfile
    (OUT/'following').mkdir(exist_ok=True)
    copyfile(REF/'following/zrev50.png',OUT/'following/zrev50.png')
    verify_boards(1157,PRIOR,ARGS,{'zrev':SAMPLES},{'zrev':SAVE},picture,scene,pad,
        routes={'m5z':'fit-m5z-slim'},variant='MMC5-512x512',mmc5_rom=True,
        offsets=(),control='zrev50',expected=110,end=0xb8,paired={'zrev':119},wiring=evidence,
        reference=REF,replace_images=('nes-m5z.bi3',))
