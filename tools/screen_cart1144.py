"""Full reference frames for the 120 s screen. Only export hashes and frame numbers."""
from play_cart1144 import OUT,rom,script,ref,sys,Path,tempfile
from nes_screen120 import record_reference
def record(key):
    dst=OUT/'screen'/key
    work=dst/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    script(dst,9999)
    lua=(work/'play1102.lua').read_text()
    pad=lua[lua.index('emu.addEventCallback(function()'):lua.index('local function dump')]
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'bandai.nes'
        data=bytearray(rom(key).read_bytes())
        data[6:11]=bytes([2,0x18,0x50,0,0x20] if key=='z3' else [0,0x18,0x40,0,0])
        path.write_bytes(data)
        print(key,record_reference(dst,path,pad),flush=True)
if __name__=='__main__':
    for k in sys.argv[1:] or ['z3','dai','db']:record(k)
