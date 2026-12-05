"""Diagnose the mapper 195 reference boot without changing the user cartridge."""
from pathlib import Path
from tempfile import TemporaryDirectory
from probe_surom1085 import ROOT,MESEN
import subprocess,os,json,sys,zlib

OUT=ROOT.parent/'probes/nes-cart1103'
TESTS=ROOT/'tests/nes-functional'
def rom():
    return next(f for f in (Path.home()/'Downloads/test').glob('*.nes') if zlib.crc32(f.read_bytes())==0xc619bed9)
def capture(frame):
    OUT.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as d:
        tmp=Path(d)
        script=(TESTS/'castle1103.lua').read_text().replace('@FRAME@',str(frame))
        for token,name in [('BUS','bank.txt'),('LOG','timeline.txt'),('SHOT','frame')]:
            script=script.replace('@'+token+'@',json.dumps((tmp/name).as_posix()))
        (tmp/'run.lua').write_text(script)
        with (OUT/'mesen.log').open('wb') as log:
            result=subprocess.run([MESEN,'--testRunner',tmp/'run.lua',rom(),'--timeout=150','--doNotSaveSettings','--nes.autoConfigureInput=false','--nes.port1.type=NesController','--debug.scriptWindow.allowIoOsAccess=true','--preferences.overrideSaveDataFolder=true','--preferences.saveDataFolder='+d],cwd=d,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),timeout=180,creationflags=subprocess.CREATE_NO_WINDOW)
        for f in [*tmp.glob('frame*.png'),tmp/'timeline.txt',tmp/'bank.txt']:(OUT/f.name).write_bytes(f.read_bytes())
        result.check_returncode()
        lines=(OUT/'bank.txt').read_text().splitlines()
        assert '7 8000 06 67c9' in lines and '7 8001 0c 67ce' in lines
        flow=[line.split()[2:4] for line in lines if line.startswith('exec ')]
        loop=[['fb68','4c'],['8022','00'],['fb36','a9']]
        hits=sum(flow[i:i+3]==loop for i in range(len(flow)))
        assert hits>=8
        rows=[list(map(int,l.split())) for l in (OUT/'timeline.txt').read_text().splitlines()]
        assert rows[-1][0]==frame and all(not r[1]&24 for r in rows)
        d=rom().read_bytes()
        assert d[0x18032]==0 and d[0x8000e:0x80010]==bytes.fromhex('36 fb')
        report=dict(rom_crc32='c619bed9',mapper=195,prg_bank=12,rom_file_offset='0x18032',
                    exec_sequence=loop,loops_before_frame_30=hits,mask_samples=rows,
                    diagnosis='Reference Mesen boot loop, not enabled in firmware')
        (OUT/'castle.json').write_text(json.dumps(report,indent=2))
        print(hits,rows[-1])
if __name__=='__main__':capture(1950)
