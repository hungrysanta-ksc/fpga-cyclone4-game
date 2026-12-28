# SPDX-License-Identifier: MIT
"""Apply the M5U client only to byte-matched clients with proven routed projects."""
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile

from assemble_ff3_1050 import assemble
from image_cart1413 import check_sram
from package_boards1311 import decode, encode, sha, timing
from prepare_fps1435 import OUT as PRIOR, OLD, RTL, MODES

OUT=PRIOR.parent/'nes-window1436'
ARM=OUT/'turn'
IMAGES={'sxu':'1336/trial03','mdu':'1337/trial02','sh2u':'1339/trial01',
        'x5u':'1360/trial02','fk':'1409/fk02','m5a':'1409/m5a01','n19r':'1413/n19e'}
ROM='sink-program.hex'


def routed(tree):
    fit=OUT.parent/('nes-window'+IMAGES[tree])/'fit'
    raw=(fit/'board.rbf').read_bytes()
    for mode in MODES:
        with ZipFile(PRIOR/'handoff'/f'NES-1435-{mode.upper()}-SD-ROOT.zip') as z:
            assert decode(z.read(f'sd2snes/nes-{tree}.bi3'))==raw
    base,=[f.parent for f in fit.parent.parent.glob('**/board.rbf')
           if (f.parent/'db').is_dir() and f.read_bytes()==raw]
    source=fit/'inputs'
    old=bytes.fromhex((source/ROM).read_text())
    assert old==bytes.fromhex((OLD/'m5u'/ROM).read_text())
    # FIT regenerates these two CDC files with fitted signal names.
    # Check the routed reports and retain the post-fit constraints unchanged.
    cdc={k:sha((base/k).read_bytes()) for k in ('cdc181.sdc','cdc576.sdc')}
    for name in ('board.fit.summary','board.fit.rpt','board.sta.summary','board.sta.rpt'):
        assert (base/'output_files'/name).read_bytes()==(fit/name).read_bytes()
    for f in source.rglob('*'):
        if f.is_file() and str(f.relative_to(source)) not in cdc:
            assert f.read_bytes()==(base/f.relative_to(source)).read_bytes(), f
    out=OUT/tree
    client=out/'client'
    client.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(RTL/'m5u'/ROM,client/ROM)
    new=bytes.fromhex((client/ROM).read_text())
    assert old[5120:0x1a20]==new[5120:0x1a20] and len(new)==7168
    assert sha(new)==json.loads((PRIOR/'column/test04/result.json').read_bytes())['program_sha256']
    info=timing(fit)
    check_sram('v26' if tree=='mdu' else 'mxr' if tree in ('sh2u','x5u','m5a') else tree,fit,info)
    if not (out/'route/board.rbf').exists():
        assemble(base,out,fit,Path('C:/altera_lite/25.1std/quartus/bin64'))
    result=(out/'route/board.rbf').read_bytes()
    blob=encode(result)
    assert decode(blob)==result!=raw and len(blob)<=1048576
    (out/f'nes-{tree}.bi3').write_bytes(blob)
    info.update(fitted_cdc=cdc,base=IMAGES[tree],before=sha(raw),after=sha(result),image=sha(blob),
                previous_rom=sha(old),receiver=sha(new))
    (out/'checked.json').write_bytes((json.dumps(info,indent=2)+'\n').encode())
    print('PASS',tree,len(blob),info['min_slack_ns'],flush=True)


if __name__=='__main__':
    for tree in sys.argv[1:] or IMAGES:
        routed(tree)
