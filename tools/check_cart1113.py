"""Validate both link products, including the small MMC5 geometry."""
from pathlib import Path
from prepare_cart1113 import OUT,PRIOR,CARTS,ARGS,rom
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,drive,classify,fat16
from audit_cart1104 import audit

def check(mode):
    menu_ids(mode,OUT,0x9d)
    d=rom('castle').read_bytes()
    m=Machine(OUT/mode/'link/src',drive(d))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',0x0807fc00)==1
    assert m.u.mem_read(m.sym['nes_board_id'],1)[0]==0x9c
    assert not m.u.mem_read(m.sym['nes_cart_battery'],1)[0]
    assert classify(m,d[:16],len(d))==0x9c
    for index,value in [(6,0x51),(6,0x52),(6,0x54),(6,0x58),(7,8),(7,1),
                        (4,8),(5,32),(8,1),(8,2),(9,1),(10,7)]:
        h=bytearray(d[:16])
        h[index]=value
        assert classify(m,bytes(h),len(d))!=0x9c,(index,value)
    for delta in (-1,1):
        assert not classify(m,d[:16],len(d)+delta)
    print('PASS non-battery and legacy header',mode,flush=True)

def wiring():
    # In-memory selector experiment only. Never rewrite the cartridge.
    for mode in ('debug','release'):
        m=Machine(OUT/mode/'link/src',fat16())
        selected=[]
        for path in (Path.home()/'Downloads/nes3').rglob('*.nes'):
            h=bytearray(path.read_bytes()[:16])
            if (h[6]>>4 | (h[7]&240)) not in (1,4):continue
            assert h[6]&1 and not classify(m,bytes(h),path.stat().st_size)
            h[6]&=254
            selected.append(classify(m,bytes(h),path.stat().st_size))
        assert sorted(selected)==[0x94,0x97]
        print('PASS temporary mirroring comparison',mode)

def observe():
    from probe_surom1085 import run_script
    import struct,json,zlib
    result={}
    for path in sorted((Path.home()/'Downloads/nes3').rglob('*.nes')):
        d=path.read_bytes()
        key=f'{zlib.crc32(d):08x}'
        mapper=d[6]>>4 | (d[7]&240)
        raw=run_script('wiring-'+key,path,'wiring1113',OUT,MAPPER=mapper)
        addr,bank,ext={},{},{}
        for kind,n,total in struct.iter_unpack('<BHI',raw):
            (addr,bank,ext)[kind-1][n]=total
        assert addr
        r=dict(header=d[:16].hex(),writes={f'{n:04x}':addr[n] for n in sorted(addr)})
        if bank:
            r.update(chr_0_3=sum(k for n,k in bank.items() if n<4),
                     chr_128_255=sum(k for n,k in bank.items() if n>=128),max_chr=max(bank))
        if ext:r['external_values']=sorted(ext)
        result[key]=r
        print(key,r,flush=True)
    (OUT/'wiring.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS,state_size=22280)
    menu(OUT,CARTS)
    for folder in ('nes2','test','nes3'):
        audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=33)
    wiring()
    from survey_cart1104 import survey
    survey(OUT=OUT,collection='nes3')
    observe()
