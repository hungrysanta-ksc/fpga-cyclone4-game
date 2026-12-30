# SPDX-License-Identifier: MIT
"""Bind each final programmer image to its actual routed inputs and receiver ROM."""
import json
import re
import sys
import traceback
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import image_nes_slots1300 as pgm
from image_cart1413 import check_sram
from package_boards1311 import decode, encode, sha, timing
from boards1458 import DATA, MISSING, NAMES, PROBES, SECOND, base, read, program
FINAL=PROBES/"nes-window1458/repeat"

LABELS=NAMES | {'chrram-debug'}


def file_map(root):
    return {f.relative_to(root).as_posix():sha(f.read_bytes()) for f in root.rglob('*') if f.is_file()}


def select(label):
    assert label in LABELS
    dst=DATA/label
    name=label.split('-')[0]
    mode='debug' if label=='chrram-debug' else 'release'
    eco=(dst/'route/identity.json').exists()
    original=base(name,mode)
    if eco and label not in SECOND:
        assert name not in MISSING
        fit=original
    else:
        fit=dst/('fit2' if (dst/'compact').exists() else 'fit')
    return dst,name,mode,eco,original,fit


def ready(label):
    dst,name,mode,eco,original,fit=select(label)
    return ((fit/'board.sta.summary').exists() and (fit/'board.rbf').exists() and
            (eco or label not in SECOND or fit==dst/'fit2'))


def audit(label):
    dst,name,mode,eco,original,fit=select(label)
    assert ready(label)
    inp=fit/'inputs'
    src=file_map(inp)
    prior=file_map(original/'inputs')
    assert src and src.keys()==prior.keys()
    if fit!=original:
        assert file_map(dst/('compact' if fit==dst/'fit2' else 'board'))==src
    changes={n for n in prior if prior[n]!=src[n]}
    expected={'nes_live_joint.sv'} if name in MISSING else set()
    if fit==dst/'fit2':
        expected.add('nes_checkpoint_spi.sv')
    if read(inp)!=read(original/'inputs'):
        expected.add('sink-program.hex')
    assert changes==expected,(label,changes,expected)
    guarded=b'.rom_ready(rom_ready && !state_sleep),.rom_request(rom_request)'
    content=(inp/'nes_live_joint.sv').read_bytes()
    assert content.count(guarded)==1
    if name in MISSING:
        assert content.replace(guarded,guarded.replace(b' && !state_sleep',b''))==(original/'inputs/nes_live_joint.sv').read_bytes()
    service=re.sub(r'\s+','',''.join((inp/'nes_rom_service.sv').read_text().splitlines()))
    assert 'rom_request=!reset&&!fault&&rom_ready&&' in service
    routed=dst/'route' if eco else fit
    client=dst/'client' if eco else inp
    rom=program(name,mode,raw=True)
    assert read(client)==rom
    if eco:
        ident=json.loads((routed/'identity.json').read_bytes())
        assert ident['board.rbf']==sha((fit/'board.rbf').read_bytes())
        assert ident['hex']==sha((client/'sink-program.hex').read_bytes())
        assert (routed/'board.rbf').read_bytes()!=(fit/'board.rbf').read_bytes()
    result=timing(fit)
    sram=fit/'sram.tsv'
    if sram.exists() and len(sram.read_text().splitlines())>1:
        check_sram('active',fit,result)
    else:
        live=re.sub(rb'\s+',b'',content)
        check_sram('mxr' if b'assignsram_drive=0;' in live else 'v26',fit,result)
    result.update(inputs_checked=len(src),fit=fit.relative_to(PROBES).as_posix(),
                  rom_update=eco,guard_added=name in MISSING,receiver_sha256=sha(rom),
                  compact=fit==dst/'fit2',changed_fit_inputs=sorted(changes))
    raw=(routed/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    return result,raw,blob


def check(label):
    dst=DATA/label
    result,raw,blob=audit(label)
    with TemporaryDirectory(prefix='nes1458-') as tmp, patch.object(pgm,'LINK',FINAL), patch.object(sys,'argv',[]):
        work=Path(tmp)
        (work/'board.rbf').write_bytes(raw)
        (work/'nes-m4b.bi3').write_bytes(blob)
        pgm.check(work)
        proof=json.loads((work/'programmer/result.json').read_bytes())
        assert proof['passed'] and proof['image_sha256']==sha(blob) and proof['rbf_sha256']==sha(raw)
    result.update(rbf_sha256=sha(raw),image_sha256=sha(blob),image_bytes=len(blob),
                  programmer_sha256=proof['programmer_sha256'],
                  programmer='final repeat FatFS and RLE, simulated GPIO')
    (dst/f"nes-{label.split('-')[0]}.bi3").write_bytes(blob)
    (dst/'verified.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',label,len(blob),result['min_slack_ns'],flush=True)


if __name__=='__main__':
    pending=[n for n in sorted(LABELS) if ready(n) and not (DATA/n/'verified.json').exists()]
    todo=pending if sys.argv[1:]==['--ready'] else sys.argv[1:] or sorted(LABELS)
    failed=[]
    for n in todo:
        try:
            check(n)
        except Exception:
            failed.append(n)
            traceback.print_exc()
    assert not failed,failed
