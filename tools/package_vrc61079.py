"""Check the saved staircase route before promoting the routed VRC6 board."""
import json
import re
import zipfile
from check_ff3_backdrop1046 import captured, check
from check_tenchi1071 import inspect_plans
from package_mixed1068 import digest, programmer, timing
from prepare_vrc61079 import OUT, PRIOR
from probe_vrc61078 import ROOT, ROM


def verify_route():
    def read(name):
        return (OUT/name).read_text(errors='replace')
    def recorded(name):
        text=read(name+'/vsim.log')
        assert 'PASS recorded PPU pins' in text
        return {int(f):(int(v),int(e,16),int(p,16),int(g),int(n))
                for f,v,e,p,g,n in re.findall(r'# FIELD (\d+) (\d) (\w+) (\w+) (\d+) (\d+)',text)}
    def pixels(text):
        return {int(f):bytes.fromhex(data) for f,data in re.findall(r'^# SOURCE (\d+) ([0-9a-f]+)$',text,re.M)}
    baseline=read('nes-vrc61078-b-physical/resume-24-vsim.log')
    assert 'PASS VRC6 physical slot transport' in baseline
    rows={int(f):(int(v),int(e,16),int(p,16))
          for f,v,e,p in re.findall(r'# REPLAY frame=(\d+) up=\d valid=(\d) err=(\w+) patch=(\w+)',baseline)}
    assert all(rows[f]==(0,0,8) for f in range(38,58))
    assert all(rows[f]==(0,0x800,0) for f in range(58,73))
    control=recorded('pins-control')
    new=recorded('pins-split')
    assert new.keys()==control.keys() and {56,57,58,59}<=new.keys()
    assert all(control[f][:3]==rows[f] for f in control), control
    assert all(v[:3]==(1,0,0) for v in new.values()), new
    expected=pixels(read('pins-control/vsim.log'))
    assert expected==pixels(read('pins-split/vsim.log')) and expected.keys()==new.keys()
    assert all(len(p)==57344 for p in expected.values())
    assert len(set(expected[57]))==1 and len(set(expected[58]))>1
    pattern=ROM.read_bytes()[16+262144:]
    report={}
    for mode in ('debug','release'):
        src=OUT/mode/'link/src'
        def verify(log, samples):
            records=[(f,data) for f,data in captured(log) if f in samples]
            rendered=check(src,[],records,board=0x8d,inspect_frame=inspect_plans(samples,pattern))
            assert rendered.keys()==samples.keys() and all(r['reconstructed_mismatches']==0 for r in rendered.values()), rendered
            return rendered
        report[mode]={'transition':verify(OUT/'pins-split/vsim.log',expected)}
        for bank in 'ab':
            path=f'nes-vrc61079-{bank}-spi-short/resume-24-vsim.log'
            spi=read(path)
            assert 'PASS VRC6 physical slot transport' in spi
            source=pixels(spi)
            assert source.keys()=={3}
            report[mode][bank]=verify(OUT/path,source)
    return report


def package():
    report=dict(edition=1079,frames=verify_route(),archives={})
    report['fit']=timing(OUT/'fit-split')
    image,report['programmer']=programmer(OUT/'fit-split',OUT,1079)
    previous=json.loads((ROOT/'analysis/nes-vrc61078.json').read_bytes())
    for mode,old in previous['archives'].items():
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        arm=json.loads((OUT/f'arm-{mode}.json').read_bytes())
        assert arm['sha256']==digest(fw)
        prior=PRIOR/old['zip']
        assert digest(prior.read_bytes())==old['sha256']
        with zipfile.ZipFile(prior) as z:
            files={n:z.read('sd2snes/'+n) for n in old['files']}
        assert {n:digest(v) for n,v in files.items()}==old['files']
        files.update({'nes-vrc6.bi3':image,'firmware.stm':fw})
        manifest=dict(edition=1079,profile=mode,files={n:digest(v) for n,v in files.items()})
        target=OUT/f'NES-1079-{mode.upper()}-SD-ROOT.zip'
        temp=target.with_suffix('.tmp')
        with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
            for name,data in files.items():
                z.writestr('sd2snes/'+name,data)
            z.writestr('manifest.json',json.dumps(manifest,indent=2))
            z.write(ROOT/'docs/nes-vrc6-slot1079.ko.md','README-KO.txt')
        with zipfile.ZipFile(temp) as z:
            assert z.testzip() is None
            assert all(digest(z.read('sd2snes/'+n))==h for n,h in manifest['files'].items())
        temp.replace(target)
        report['archives'][mode]=dict(zip=target.name,sha256=digest(target.read_bytes()),arm=arm,**manifest)
    (ROOT/'analysis/nes-vrc61079.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    package()
