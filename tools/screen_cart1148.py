"""Full reference frames for the 120 s screen. Only export hashes and frame numbers."""
from play_cart1148 import GAMES,controls,OUT,rom,script,ref,sys,Path,tempfile
from nes_screen120 import record_reference
def record(key,*,OUT=OUT,controls=controls,rom=rom):
    dst=OUT/'screen'/key
    work=dst/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    script(dst,9999)
    lua=controls((work/'play1102.lua').read_text(),key)
    pad=lua[lua.index('emu.addEventCallback(function()'):lua.index('local function dump')]
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'uxrom.nes'
        data=bytearray(rom(key).read_bytes())
        path.write_bytes(data)
        print(key,record_reference(dst,path,pad),flush=True)
if __name__=='__main__':
    for k in sys.argv[1:] or list(GAMES):record(k)
