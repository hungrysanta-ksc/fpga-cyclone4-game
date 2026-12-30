# SPDX-License-Identifier: MIT
"""Mirror LAG's no-raw direct scroll stream to an otherwise unused channel."""
from hashlib import sha256
from pathlib import Path
import json
import shutil
from zipfile import ZipFile

PROBES=Path(__file__).resolve().parents[2]/'probes'
ROOT=PROBES/'nes-window1456/hdma'
BASE=PROBES/'nes-window1447'
OLD=BASE/'lag/fit/inputs'
DEST=ROOT/'lag'
SOURCE=PROBES/'nes-ff3-1050/client'
BEFORE='42216efb6c1afad3afa3ece236dfee0b58b1e8618747996a61a08fa7cf7dff98'


def sha(b):
    return sha256(b).hexdigest()


def program():
    image=(BASE/'nes-lag.bi3').read_bytes()
    from package_boards1311 import decode
    assert decode(image)==(BASE/'lag/fit/board.rbf').read_bytes()
    for mode in ('DEBUG','RELEASE'):
        with ZipFile(PROBES/f'nes-window1455/handoff/NES-1455-{mode}-SD-ROOT.zip') as z:
            assert z.read('sd2snes/nes-lag.bi3')==image
    original=bytes.fromhex((OLD/'sink-program.hex').read_text())
    assert sha(original)==BEFORE and len(original)==0x1c00
    assert original[:0x1400]==bytes.fromhex((SOURCE/'sink-program.hex').read_text())[:0x1400]
    body=(SOURCE/'body.bin').read_bytes()
    assert body[0xc57:0xc5b]==bytes.fromhex('22 20 94 00')
    assert body[0xd0c:0xd2c]==bytes.fromhex(
        'a903 8d1043 a90d 8d1143 a900 8d1243 a97f 8d1443 ad2110 18 6965 8d1343 208431')
    assert body[0x11d2:0x11de]==bytes.fromhex('22349400 ea60 222a9400 ea60')
    assert body[0x1184:0x1189]==bytes.fromhex('ad4012 f04f')
    for program in (body,original[0x1400:]):
        assert not any(bytes([i,0x43]) in program for i in range(0x40,0x50))
    assert original[0x1420:0x143e]==b''.join(bytes([0xa9,v])+bytes.fromhex('8f063c7e 8d0c42 6b') for v in (0,2,14))
    assert original[0x1491:0x1494]==bytes.fromhex('8d0c42')
    assert original[0x185a:0x1861]==bytes.fromhex('af063c7e 8d0c42')
    # $7e:2c57 already disabled HDMA. CH1 configuration is complete
    # and DBR=0, A8 at $7e:31d8. The raw JSL to $9434 is untouched.
    # No DMA or stack inside the hook. Preserve the original A, flags
    # and RTL. Menu resume replays the active mask saved at $7e:3c06.
    p=bytearray(original)
    tail=0x1bc4
    hook=bytes.fromhex(
        'a903 8d4043 a90d 8d4143 9c4243 ad1343 8d4343 a97f 8d4443 '
        'a912 8f063c7e 8d0c42 a902 6b')
    assert tail+len(hook)<len(p) and set(p[tail:])=={255}
    p[tail:tail+len(hook)]=hook
    p[0x142a:0x142d]=b'\x4c'+(tail+0x8000).to_bytes(2,'little')
    assert p[:0x142a]==original[:0x142a] and p[0x1434:tail]==original[0x1434:tail]
    return bytes(p)


def prepare():
    data=program()
    shutil.copytree(OLD,DEST,dirs_exist_ok=True)
    (DEST/'sink-program.hex').write_bytes(b''.join(b'%02x\n'%v for v in data))
    assert bytes.fromhex((DEST/'sink-program.hex').read_text())==data
    record=dict(original=BEFORE,program=sha(data),size=len(data),enable=18,raw=14,
                previous_image_sha256=sha((BASE/'nes-lag.bi3').read_bytes()))
    (ROOT/'program.json').write_text(json.dumps(record,indent=2)+'\n')
    print(record)



def sources(b):
    return {p.relative_to(b).as_posix():sha(p.read_bytes()) for p in b.rglob('*') if p.is_file()}


def image(arm,fit):
    from image_cart1413 import check_sram
    from package_boards1311 import timing,encode,decode
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    import image_nes_slots1300 as pgm
    import sys
    current=sources(DEST)
    prior=sources(OLD)
    assert current==sources(fit/'inputs')
    assert current.keys()==prior.keys()
    changed=[name for name in current if prior[name]!=current[name]]
    assert changed==['sink-program.hex']
    p=program()
    assert p==bytes.fromhex((fit/'inputs/sink-program.hex').read_text())
    stats=timing(fit)
    check_sram('lag',fit,stats)
    assert stats['STA_checks']==57 and stats['min_slack_ns']>=0 and stats['sram_pin_paths']==204
    raw=(fit/'board.rbf').read_bytes()
    blob=encode(raw)
    assert raw and decode(blob)==raw and len(blob)<=1048576
    with TemporaryDirectory(prefix='nes1456-') as tmp, patch.object(pgm,'LINK',arm.resolve()), patch.object(sys,'argv',[]):
        work=Path(tmp)
        (work/'board.rbf').write_bytes(raw)
        (work/'nes-m4b.bi3').write_bytes(blob)
        pgm.check(work)
        proof=json.loads((work/'programmer/result.json').read_text())
        assert proof['passed'] and proof['image_sha256']==sha(blob) and proof['rbf_sha256']==sha(raw)
    stats.update(program=sha(p),inputs_checked=len(current),modified=changed,rbf_sha256=sha(raw),
                 image_sha256=sha(blob),image_bytes=len(blob),programmer_sha256=proof['programmer_sha256'])
    (ROOT/'nes-lag.bi3').write_bytes(blob)
    (ROOT/'lag-fit.json').write_text(json.dumps(stats,indent=2)+'\n')
    print('PASS LAG',len(blob),stats['min_slack_ns'],flush=True)


if __name__=='__main__':
    import sys
    if not sys.argv[1:]:prepare()
    elif sys.argv[1]=='image':
        image(Path(sys.argv[2]) if len(sys.argv)>2 else ROOT.parent/'candidate',
              Path(sys.argv[3]) if len(sys.argv)>3 else ROOT/'fit')
    else:raise SystemExit('hdma1456.py [image [ARM [FIT]]]')
