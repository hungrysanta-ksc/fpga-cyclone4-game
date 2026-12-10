"""Gameplay checkpoint, serial bus and physical ROM loader."""
from play_cart1135 import *
from test_cart1102 import seed
from test_cart1105 import test
from test_cart1115 import display
import loader_cart1102 as spi
import struct

def scene(key):
    state=seed(key,OUT=OUT)
    row=list(map(int,(OUT/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()))
    assert row[0]==3900 and row[8]==30 and row[13]==0 and max(row[-8:])<128
    banks=sum(v<<(7*i) for i,v in enumerate(row[-8:]))|(row[14]<<56)|(row[10]<<60)
    # IRQ is disabled here and the next enable reloads the full latch.
    control=(row[12]<<16)|(row[11]<<24)|(1<<58)
    struct.pack_into('<QQ',state,33*8,banks,control)
    state[2*8+4]&=~8
    return state

def boot_serial():
    writes=[v for _,a,v in struct.iter_unpack('<HHB',(OUT/'writes.bin').read_bytes()) if a==0x800d]
    assert len(writes)==9728 and writes.count(224)==128*9
    path=OUT/'serial.txt'
    path.write_text(''.join(f'{v:02x}\n' for v in writes))
    return path

if __name__=='__main__':
    for kind in sys.argv[1:] or ['cache','registers','loader','game','display']:
        if kind=='game':test('knight',scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES)
        elif kind=='display':display('knight',OUT=OUT,GAMES=GAMES,edition=1135)
        elif kind=='registers':spi.run('registers-b159',OUT/'b159','bandai1135_tb',
            (spi.TESTS/'bandai1135_tb.sv').read_text(),'cart_nrom nes_local_memory nes_native_ciram165 nes_checkpoint_memory',OUT=OUT,pins=boot_serial())
        elif kind=='cache':
            ref=(OUT.with_name('nes-cart1104')/'m4b/nes_rom_service.sv').read_text()
            spi.run('cache',OUT/'b159','cache1135_tb',ref.replace('module nes_rom_early','module nes_rom_original')+
                    (spi.TESTS/'cache1135_tb.sv').read_text(),'nes_rom_service',OUT=OUT)
        elif kind=='loader':spi.loader('b159',OUT=OUT,CARTS=CARTS)
        else:raise ValueError(kind)
