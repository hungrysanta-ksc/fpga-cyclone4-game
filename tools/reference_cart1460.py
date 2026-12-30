# SPDX-License-Identifier: MIT
from pathlib import Path
import tempfile
from struct import unpack_from
import io,json
from PIL import Image
from nes_library1458 import rom
from prepare_cart1460 import OUT
from probe_surom1085 import run_script

def run(game):
    with tempfile.TemporaryDirectory() as temp:
        pins=Path(temp)/"gun1460.pins"
        trace=run_script(game,rom(0x592d3855),'cart1460',OUT,disable_db=True,
                     PINS=json.dumps(pins.as_posix(),ensure_ascii=False))
        (OUT/"gun.pins").write_bytes(pins.read_bytes())
    pos=0
    images=[]
    while pos<len(trace):
        t,changes,hi,n=unpack_from('<IIII',trace,pos)
        pos+=16
        images.append(Image.open(io.BytesIO(trace[pos:pos+n])))
        pos+=n
    assert t==2400 and pos==len(trace) and changes>0
    sheet=Image.new('RGB',(5*152,((len(images)+4)//5)*138))
    for i,img in enumerate(images):
        sheet.paste(img.resize((152,138)),(152*(i%5),138*(i//5)))
    sheet.save(OUT/(game+'.png'))
    print(game,t,changes,hi,flush=True)
if __name__=='__main__':
    run('gun')
