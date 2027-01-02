# SPDX-License-Identifier: MIT
"""Qualification copies only. Bind each candidate to the shipped 1467 image."""
from prepare_cart1467 import OUT as BASE,sources,client,read
from image_fps1462 import IMAGES
from package_boards1311 import decode,sha,timing
from shutil import copytree,copyfile
from zipfile import ZipFile
import json

OUT=BASE.parent/'nes-window1468'
KEYS=[k for k,v in json.loads((BASE/'audit.json').read_text()).items() if v['status']=='separate']
PILOTS=['mxr','v26','gim','v47']
RASTER='nes_native_raster181.sv'
CAP='nes_patch_capture181.sv'
FRAME='nes_native_frame201.sv'

def change(p,a,b):
    text=p.read_bytes()
    assert text.count(a.encode())==1,(p,a)
    p.write_bytes(text.replace(a.encode(),b.encode()))

def prepare(k,b,z):
    image=z.read('sd2snes/nes-'+k+'.bi3')
    if (b.parent/'board.rbf').exists():
        fit=b.parent
        raw=decode(image)
        if raw!=(fit/'board.rbf').read_bytes():
            assert raw==(fit.parent/'route/board.rbf').read_bytes()
        report=timing(fit)
    else:
        report=json.loads((IMAGES/k/'verified.json').read_text())
        assert report['image_sha256']==sha(image)
        if report['compact']:b=OUT.parent/report['fit']/'inputs'
    d=OUT/k/'board'
    copytree(b,d,dirs_exist_ok=True)
    if read(d)!=read(client(k)):copyfile(client(k)/'sink-program.hex',d/'sink-program.hex')
    assert read(d)==read(client(k))
    capture=(d/CAP).read_text()
    assert 'dot>=2 && dot<=257' in capture
    if 'pixel_valid && color!=backdrop' in capture:
        kind='full'
        signal='non_backdrop'
        assert '.backdrop(palette[5:0])' in (d/FRAME).read_text()
    else:
        # V47 must retain its separate left-eight-pixel policy unchanged.
        kind='left8' if 'non_backdrop' in capture else 'absent'
        signal='ink1468'
        change(d/CAP,'module nes_patch_capture181(','''module nes_patch_capture181(input wire [5:0] bg1468, output reg ink1468,''')
        change(d/CAP,'wire [8:0] x=',"""always @(posedge clk)begin
  if(reset || release_frame || (ce_after && visible && dot==1))ink1468<=0;
  else if(pixel_valid && color!=bg1468)ink1468<=1;
 end
 wire [8:0] x=""")
        change(d/FRAME,'nes_patch_capture181 pixels(','''wire ink1468;
 nes_patch_capture181 pixels(.bg1468(palette[5:0]),.ink1468(ink1468),''')
        change(d/FRAME,'nes_native_raster181 raster(','nes_native_raster181 raster(.ink1468(ink1468),')
        change(d/RASTER,'module nes_native_raster181(','module nes_native_raster181(input wire ink1468,')
    prefix="7'd0,bank,"+("(layers_off ? 8'd0 : {" if k in ('v26','vrc6') else '')
    change(d/RASTER,prefix+"3'b0,",prefix+"!"+signal+" && line_mask[3] && !line_mask[0],2'b0,")
    return dict(source=kind,old_image=sha(image),prior={f:report[f] for f in ('LE','LAB','M9K','min_slack_ns')},
                inputs={n:sha((d/n).read_bytes()) for n in [CAP,FRAME,RASTER,'nes_patch_rows181.sv','nes_native_export203.sv','sink-program.hex']})

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    boards=sources()
    with ZipFile(BASE/'handoff/NES-1467-RELEASE-SD-ROOT.zip') as z:
        audit={k:prepare(k,boards[k],z) for k in KEYS}
    assert len(audit)==33
    (OUT/'review.json').write_text(json.dumps(audit,indent=2))
