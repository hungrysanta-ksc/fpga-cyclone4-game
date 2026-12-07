"""Check ARM loading and menu via the independent card model and Mesen."""
from prepare_cart1160 import OUT,PRIOR,RAM,Path
from check_cart1102 import menu,debug_crc,run
from zlib import crc32
import json

def route(tag):
    crc=int(json.loads((PRIOR/(tag+'.json')).read_text())['crc32'],16)
    raw=next(d for p in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(d:=p.read_bytes())==crc)
    ident,name=(0xb9,'m5p') if tag=='z2' else (0xb8,'m5g')
    assert debug_crc(raw,OUT,ident)==1
    report=run(ident,OUT,1,raw=raw,image='/sd2snes/nes-'+name+'.bi3',
               slot_replies=[bytes([ident,0x82,0])+(len(raw)-16).to_bytes(3,'big')])
    assert report['stage_blocks']==2048 and report['menu_released']
    print(tag,report,flush=True)
    (OUT/f'{tag}-route.json').write_text(json.dumps(report))

if __name__=='__main__':
    for tag in RAM:route(tag)
    menu(OUT,list(RAM),settle=False)
