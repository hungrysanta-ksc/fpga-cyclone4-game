# SPDX-License-Identifier: MIT
"""Verify the new MMC5 image, the linked ARM and the complete SD roots."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
from prepare_boards1311 import REPO
from prepare_cart1454 import ARM, OUT
import image_nes_slots1300 as pgm
from package_boards1311 import sha,encode,decode,timing

BOARDS={'jbk':('jbr','share','fit01')}

def image(k):
    case,build,trial=BOARDS[k]
    root=OUT/case
    fit=root/trial
    from board_cart1454 import BASE as old,generate
    def files(b):
        return {f.relative_to(b).as_posix():sha(f.read_bytes()) for f in b.rglob('*') if f.is_file()}
    current=files(root/build/k)
    assert current==files(fit/'inputs')
    generate(root/'rebuild')
    assert current==files(root/'rebuild'/k)
    prior=files(old)
    assert not prior.keys()-current.keys()
    changed=sorted(n for n in current if current[n]!=prior.get(n))
    assert changed==['nes_chr_snapshot.sv','nes_live_joint.sv'],changed
    from image_cart1413 import check_sram
    info=timing(fit)
    check_sram(k,fit,info)
    info.update(inputs_checked=len(current),modified=changed)
    raw=(fit/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    with TemporaryDirectory(prefix='nes1454-') as tmp, patch.object(pgm,'LINK',ARM.resolve()), patch.object(sys,'argv',[]):
        work=Path(tmp)
        (work/'board.rbf').write_bytes(raw)
        (work/'nes-m4b.bi3').write_bytes(blob)
        pgm.check(work)
        proof=json.loads((work/'programmer/result.json').read_text())
        assert proof['passed'] and proof['image_sha256']==sha(blob) and proof['rbf_sha256']==sha(raw)
    info.update(rbf_sha256=sha(raw),image_sha256=sha(blob),image_bytes=len(blob),
                programmer_sha256=proof['programmer_sha256'])
    (OUT/f'nes-{k}.bi3').write_bytes(blob)
    (OUT/f'{k}-fit.json').write_text(json.dumps(info,indent=2)+'\n')
    print('PASS',k,len(blob),info['min_slack_ns'],flush=True)

if __name__=='__main__':image('jbk')
