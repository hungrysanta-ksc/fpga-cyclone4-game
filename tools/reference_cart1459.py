# SPDX-License-Identifier: MIT
from pathlib import Path
import tempfile
from struct import unpack_from
import sys,io,json
from zlib import crc32
from PIL import Image
from check_cart1459 import crcs,rom
from prepare_cart1459 import OUT
from probe_surom1085 import run_script

def run(game,save=None):
    if save:
        data=save.read_bytes()
        assert unpack_from('<9I',data)==(0x5353454e,1,crcs[game],655360,0,8192,2,crc32(data[36:]),crc32(data[:32]))
    with tempfile.TemporaryDirectory() as temp:
        pins=Path(temp)/"goemon1459.pins"
        trace=run_script(game,rom(crcs[game]),'cart1459',OUT,disable_db=True,
                     PINS=json.dumps(pins.as_posix(),ensure_ascii=False),
                     SAVE=json.dumps(save.resolve().as_posix()) if save else 'false')
        if not save:(OUT/"goemon.pins").write_bytes(pins.read_bytes())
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
    if len(sys.argv)>1:
        run('mother',Path(sys.argv[1]))
    run('goemon')
