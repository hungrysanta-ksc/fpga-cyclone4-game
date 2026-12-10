"""Compare raw iNES and Mesen DB metadata without modifying the supplied files."""
from prepare_cart1122 import OUT, Path, crc32
from probe_surom1085 import run_script
from survey_cart1104 import FIELDS
from tempfile import TemporaryDirectory
import json, hashlib

DB=Path('C:/works/emucap/adapters/mesen2/work/mesen/UI/Dependencies/MesenNesDB.txt')


def sample(tag,path,mapper,disable_db=False):
    txt,png=run_script(tag,path,'survey1104',OUT,disable_db=disable_db,MAPPER=mapper).split(b'\n',1)
    assert png.startswith(b'\x89PNG') and len(txt.split())==len(FIELDS)
    (OUT/(tag+'.png')).write_bytes(png)
    row=dict(zip(FIELDS,map(int,txt.split())))
    assert row['frames']==1200
    return dict(**row,png_sha256=hashlib.sha256(png).hexdigest())


def survey():
    db={s[:8]:s.split(',') for s in DB.read_text(encoding='utf8').splitlines() if s[8:9]==','}
    refs={}
    for f in sorted((Path.home()/'Downloads/nes4').glob('*.nes')):
        d=f.read_bytes()
        assert d[:4]==b'NES\x1a' and not d[6]&4 and len(d)==16+16384*d[4]+8192*d[5]
        key=f'{crc32(d):08x}'
        payload=f'{crc32(d[16:]):08X}'
        record=db[payload]
        mapper=d[6]>>4|(d[7]&240)
        alternate=int(record[5])
        assert (int(record[6]),int(record[7]))==(16*d[4],8*d[5])
        raw=sample('ref-'+key,f,mapper)
        r=dict(**raw,header=d[:16].hex(),payload_crc=payload,db_mapper=alternate,
               db_submapper=record[15],db_mirror=record[12],db_board=record[2],db_save=record[10])
        if mapper!=alternate or ('v' if d[6]&1 else 'h')!=record[12]:
            assert d[7]&12==0 and record[12] in ('v','h')
            h=bytearray(d[:16])
            h[6]=(alternate&15)<<4 | (record[12]=='v') | (int(record[11])<<1)
            h[7]=alternate&240
            r['without_db']=sample('strict-'+key,f,mapper,True)
            with TemporaryDirectory(prefix='nes4-') as tmp:
                x=Path(tmp)/'test.nes'
                x.write_bytes(h+d[16:])
                r['variant']=sample('variant-'+key,x,alternate,True)
                r['variant']['header']=h.hex()
        assert f.read_bytes()==d
        refs[key]=r
        print(key,mapper,alternate,raw['enabled'],r.get('variant',{}).get('enabled'),flush=True)
    (OUT/'reference.json').write_text(json.dumps(refs,indent=2))


if __name__=='__main__':survey()
