"""Observe register use on the deferred nes2 cartridges, keeping images local."""
from prepare_cart1104 import OUT
from pathlib import Path
from probe_surom1085 import run_script
import json,zlib
FIELDS='frames first_enabled enabled writes low6000 high7000 mirror_mask protect_writes irq_enables max_chr_reg max_prg_reg exram_mode_mask battery work'.split()

def survey(*,OUT=OUT,collection='nes2'):
    folder=Path.home()/'Downloads'/collection
    files={f'{zlib.crc32(p.read_bytes()):08x}':p for p in folder.rglob('*.nes')}
    results={}
    for r in json.loads((OUT/f'audit-{collection}.json').read_bytes()):
        if r['result']!='unsupported':continue
        crc=r['crc32']
        raw=run_script('ref-'+crc,files[crc],'survey1104',OUT,MAPPER=r['mapper'])
        txt,img=raw.split(b'\n',1)
        assert img.startswith(b'\x89PNG') and len(txt.split())==len(FIELDS)
        (OUT/('ref-'+crc+'.png')).write_bytes(img)
        results[crc]=dict(zip(FIELDS,map(int,txt.split())))
        assert results[crc]['frames']==1200
        print(crc,txt,flush=True)
        (OUT/'reference.json').write_text(json.dumps(results,indent=2))

if __name__=='__main__':survey()
