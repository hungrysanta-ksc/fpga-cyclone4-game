"""Package verified ARM binaries over the fitted 1074 boards."""
import json
import struct
import zipfile
import zlib
from pathlib import Path

from check_cart_state1059 import state
from check_nes_retail_return1054 import run
from package_voyage1073 import digest
from prepare_voyage1073 import ROOT
from prepare_voyage1075 import BASE, OUT
from probe_exrom1072 import GAMES


def verify_return():
    name,crc=GAMES['voyage']
    raw=(Path.home()/'Downloads/test'/name).read_bytes()
    assert zlib.crc32(raw)==crc
    result=run(0x8c,OUT,1,raw=raw,image='/sd2snes/nes-ex5.bi3')
    assert result['menu_released']
    (OUT/'return.json').write_text(json.dumps(result))


def package():
    old=json.loads((ROOT/'analysis/nes-voyage1074.json').read_bytes())
    result=dict(edition=1075, board_sha256=old['archives']['debug']['files']['nes-ex5.bi3'],
                replay=json.loads((OUT/'plans.json').read_bytes()),
                menu=json.loads((OUT/'return.json').read_bytes()),archives={})
    assert result['menu']['menu_released']
    for mode,prior in old['archives'].items():
        state_bytes=state(0x8c,GAMES['voyage'][1],0x140000,22280,root=OUT,mode=mode)
        assert state_bytes==22280
        source=BASE/prior['zip']
        assert digest(source.read_bytes())==prior['sha256']
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inverse=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and size+512==len(fw)<=212992
        assert (inverse^0xffffffff)==crc==zlib.crc32(fw[512:])
        for label,ext in [('progress','txt'),('game-last','txt'),('frame','bin'),('stop','bin')]:
            assert (f'nes-{label}-debug1075.{ext}'.encode() in fw)==(mode=='debug')
        assert result['board_sha256']==prior['files']['nes-ex5.bi3']
        with zipfile.ZipFile(source) as z:
            files={n:z.read('sd2snes/'+n) for n in prior['files']}
        assert {n:digest(v) for n,v in files.items()}==prior['files']
        files['firmware.stm']=fw
        hashes={n:digest(v) for n,v in files.items()}
        manifest=dict(edition=1075,profile=mode,files=hashes)
        path=OUT/f'NES-1075-{mode.upper()}-SD-ROOT.zip'
        temp=path.with_suffix('.tmp')
        with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
            for name,data in files.items():
                z.writestr('sd2snes/'+name,data)
            z.writestr('manifest.json',json.dumps(manifest,indent=2))
            z.write(ROOT/'docs/nes-voyage1075.ko.md','README-KO.txt')
        with zipfile.ZipFile(temp) as z:
            assert z.testzip() is None
            assert all(digest(z.read('sd2snes/'+n))==h for n,h in hashes.items())
        temp.replace(path)
        result['archives'][mode]=dict(zip=path.name,flash=len(fw),state_bytes=state_bytes,
                                     sha256=digest(path.read_bytes()),**manifest)
    (ROOT/'analysis/nes-voyage1075.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())


if __name__=='__main__':
    verify_return()
    package()
