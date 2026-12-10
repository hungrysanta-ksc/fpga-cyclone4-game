"""Test local .nes files against both header selectors and both final loader paths."""
from prepare_cart1104 import OUT,PRIOR
from check_surom1085 import Machine,fat16,classify,debug_crc,run
from pathlib import Path
from hashlib import sha256
import json,sys,zlib,re

def audit(folder,*,OUT=OUT,PRIOR=PRIOR,count=26):
    cpu={(edition,mode):Machine(edition/mode/'link/src',fat16())
         for edition in (PRIOR,OUT) for mode in ('debug','release')}
    c=(OUT/'debug/link/src/nes_menu_diagnostic.c').read_text()
    names=re.findall(r'"([\w-]+)\\0"',next(t for t in c.splitlines() if 'const char boards[]' in t))
    assert len(names)==count
    rows=[]
    seen={}
    for f in sorted(folder.rglob('*.nes')):
        d=f.read_bytes()
        crc=zlib.crc32(d)
        key=sha256(d).digest()
        ids=[classify(m,d[:16],len(d)) for m in cpu.values()]
        assert ids[0]==ids[1] and ids[2]==ids[3]
        before,b=ids[0],ids[2]
        row=dict(crc32=f'{crc:08x}',mapper=d[6]>>4|(d[7]&240),prg_KiB=d[4]*16,chr_KiB=d[5]*8,
                 prior_id=before,header_id=b)
        rows.append(row)
        if not b:
            row['result']='deferred' if crc==0xc619bed9 else 'unsupported'
        elif d[7]&12!=8 and (
                (b==0xaa and crc not in (0x2688c123,0xae9a9c3d) and not (count>=49 and crc==0x58b95757))
                or (b==0xac and crc!=0x5de78f74)):
            assert not debug_crc(d,OUT,b)
            assert run(b,OUT,1,raw=d,reject_crc=True)['rejected_before_start']
            row['result']='ambiguous_fcg'
        elif key in seen:
            row.update(seen[key])
        else:
            if b==0xaa and crc==0x2688c123:b=0xa9
            if count>=49 and b==0xaa and crc==0x58b95757:b=0xab
            if b==0x86 and not d[8]:
                if crc==0xa1489f3e or (crc==0x69ecbeaa and '0x69ecbeaau' in (OUT/'debug/link/src/nes_mmc479.h').read_text()) or (crc==0xc913299c and '0xc913299cu' in (OUT/'debug/link/src/nes_mmc479.h').read_text()):
                    b=0x8f
            name='m165x' if b==0x8e and len(d)==0xc0010 else names[b-0x7c]
            if b==0x97 and d[6]&1:name='m4sv'
            if b==0x98 and d[6]&1:name='m4lv'
            if b==0x89 and len(d)==16+131072:name='m4tv'
            if b==0xa9 and len(d)==0x80010:name='b159x'
            if b==0xa8 and len(d)==0x60010:name='t48x'
            assert debug_crc(d,OUT,b)==1,(row,'debug')
            check=run(b,OUT,1,raw=d,image='/sd2snes/nes-'+name+'.bi3')
            assert check['menu_released'] and check['stage_blocks']==(len(d)-16)//512
            row.update(result='loader_pass',board=name,pages=check['stage_blocks'])
            seen[key]=row
        print(row,flush=True)
        (OUT/('audit.json' if folder.name=='test' else 'audit-'+folder.name+'.json')).write_text(json.dumps(rows,indent=2))

    return rows

if __name__=='__main__':audit(Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/'Downloads/test')
