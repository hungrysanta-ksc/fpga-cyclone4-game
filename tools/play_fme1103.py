"""Capture the first match and the FME-7 register writes of the local test cartridge."""
from play_castle1103 import OUT,TESTS
from probe_surom1085 import run_script
from pathlib import Path
import zlib,sys
def rom():
    return next(f for f in (Path.home()/'Downloads/test').glob('*.nes') if zlib.crc32(f.read_bytes())==0x4f565c1e)
def capture(frame):
    OUT.mkdir(exist_ok=True,parents=True)
    data=run_script('danpei',rom(),'fme1103',OUT,FRAME=frame)
    sig=b'\x89PNG\r\n\x1a\n'
    head,*shots=data.split(sig)
    for i,s in enumerate(shots):(OUT/f'dan{i}.png').write_bytes(sig+s)
    info=head.split(b'\n',1)[0]
    print(info[:240],len(shots))
    if info==b'NO_MATCH':raise ValueError('NMI scene missing')
if __name__=='__main__':capture(int(sys.argv[1]) if len(sys.argv)>1 else 2700)
