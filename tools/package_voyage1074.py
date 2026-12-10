"""Keep the verified 1073 contents except the Voyage FPGA and diagnostic ARM."""
import json
import struct
import zipfile
import zlib

from package_voyage1073 import CRC, digest, programmer, timing
from prepare_voyage1073 import ROOT
from prepare_voyage1074 import BASE, OUT


def package():
    old = json.loads((ROOT/'analysis/nes-voyage1073.json').read_bytes())
    wire = json.loads((OUT/'capture.json').read_bytes())
    assert wire['arm']['1074-debug']['accepted_new_packets']==len(wire['blocks'])
    fit = timing(OUT/'fit')
    image, checked = programmer(OUT/'fit', OUT, 1074)
    result = dict(edition=1074, crc32=f'{CRC:08x}', fit=fit, programmer=checked, wire=wire, archives={})
    result['archives']=build_archives(old,BASE,OUT,1074,image)
    (ROOT/'analysis/nes-voyage1074.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())


def build_archives(old,previous,work,edition,image):
    archives={}
    for mode, prior in old['archives'].items():
        path = previous/prior['zip']
        assert digest(path.read_bytes())==prior['sha256']
        with zipfile.ZipFile(path) as archive:
            files = {name:archive.read('sd2snes/'+name) for name in prior['files']}
        assert {n:digest(v) for n,v in files.items()}==prior['files']
        fw = (work/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv = struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512 and len(fw)<=212992
        assert zlib.crc32(fw[512:])==crc==(inv^0xffffffff)
        if mode=='release':
            assert fw==files['firmware.stm']
        else:
            for label,ext in [('progress','txt'),('game-last','txt'),('frame','bin'),('stop','bin')]:
                assert f'nes-{label}-debug{edition}.{ext}'.encode() in fw
            assert b'rt=%u rx=%u video=%u' in fw
        files['firmware.stm']=fw
        files['nes-ex5.bi3']=image
        manifest=dict(edition=edition,profile=mode,files={n:digest(v) for n,v in files.items()})
        target=work/f'NES-{edition}-{mode.upper()}-SD-ROOT.zip'
        tmp=target.with_suffix('.tmp')
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as archive:
            for name,contents in files.items():
                archive.writestr('sd2snes/'+name,contents)
            archive.writestr('manifest.json', json.dumps(manifest,indent=2))
            archive.write(ROOT/f'docs/nes-voyage{edition}.ko.md','README-KO.txt')
        with zipfile.ZipFile(tmp) as archive:
            assert archive.testzip() is None
            assert all(digest(archive.read('sd2snes/'+n))==h for n,h in manifest['files'].items())
        tmp.replace(target)
        archives[mode]=dict(zip=target.name,sha256=digest(target.read_bytes()),flash=len(fw),**manifest)
    return archives


if __name__=='__main__':
    package()
