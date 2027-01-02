# SPDX-License-Identifier: MIT
"""Preserve 1458 final receiver ROMs (including the post-route table ECO)."""
from prepare_fps1462 import SOURCES,OUT,IMAGES,TARGETS
from assemble_ff3_1050 import assemble
from receiver1458 import read
from image_cart1413 import check_sram
from package_boards1311 import timing,encode,decode,sha
from pathlib import Path
from shutil import copyfile
import json,sys,re

SELECT={'191':'fit2','m5j':'fit3','chrram-debug':'fit3','sh2u':'fit3'}
def fit_for(k):
    return OUT/k/SELECT.get(k,'fit')

def client(k):
    eco=IMAGES/k/'client'
    return eco if (IMAGES/k/'route/identity.json').exists() else SOURCES[k]

def verify(k,build=False):
    fit=fit_for(k)
    inp=fit/'inputs'
    info=timing(fit)
    files={f.relative_to(inp) for f in inp.rglob('*') if f.is_file()}
    assert files=={f.relative_to(SOURCES[k]) for f in SOURCES[k].rglob('*') if f.is_file()}
    delta=sorted(f.as_posix() for f in files if (inp/f).read_bytes()!=(SOURCES[k]/f).read_bytes())
    allowed={'nes_live_joint.sv','nes_chr_snapshot.sv','sink-program.hex'}
    if k=='191':allowed.add('nes_rom_spi.sv')
    if k=='chrram-debug':allowed.add('nes_checkpoint_spi.sv')
    if SELECT.get(k)=='fit3':allowed.add('nes_diag_startup_guard.sv')
    assert 'nes_live_joint.sv' in delta and set(delta)<=allowed,(k,delta)
    for f in ('nes_live_joint.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv'):
        assert (inp/f).read_bytes()==(OUT/k/('guard' if SELECT.get(k)=='fit3' else 'board')/f).read_bytes()
    text=re.sub(r'\s+','',(inp/'nes_live_joint.sv').read_text())
    assert '.rom_ready(rom_ready&&!state_sleep)' in text
    sram=fit/'sram.tsv'
    check_sram('active' if len(sram.read_text().splitlines())>1 else
               'mxr' if 'assignsram_drive=0;' in text else 'v26',fit,info)
    rom=read(client(k))
    if k not in ('191',):
        assert sha(rom)==json.loads((IMAGES/k/'verified.json').read_bytes())['receiver_sha256']
    original=(fit/'board.rbf').read_bytes()
    update=rom!=read(inp)
    work=OUT/k
    if update:
        if build:
            jobs=[d for d in OUT.glob('ff3-fit-*') if (d/'board.rbf').exists() and
                  (d/'board.rbf').read_bytes()==original and
                  (d/'output_files/board.sof').read_bytes()==(fit/'board.sof').read_bytes()]
            job,=jobs
            (work/'client').mkdir(exist_ok=True)
            copyfile(client(k)/'sink-program.hex',work/'client/sink-program.hex')
            assemble(job,work,fit,Path('C:/altera_lite/25.1std/quartus/bin64'))
            (work/'route/binding.json').write_text(json.dumps([sha(original),sha(rom),sha((work/'route/board.rbf').read_bytes())]))
        raw=(work/'route/board.rbf').read_bytes()
        assert [sha(original),sha(rom),sha(raw)]==json.loads((work/'route/binding.json').read_bytes())
    else:raw=original
    image=encode(raw)
    assert decode(image)==raw
    info.update(receiver_sha256=sha(rom),updated_mif=update,rbf_sha256=sha(raw),
                image_sha256=sha(image),delta=delta,source={n:sha((inp/n).read_bytes()) for n in delta if n!='sink-program.hex'})
    return info,image

if __name__=='__main__':
    for k in sys.argv[1:] or TARGETS:
        result,image=verify(k,True)
        print('PASS',k,result['min_slack_ns'],flush=True)
