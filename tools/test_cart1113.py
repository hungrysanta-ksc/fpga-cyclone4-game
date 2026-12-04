"""Castlevania III stage 1. Reference mapper RAM is sampled after NMI entry."""
import sys
from prepare_cart1113 import OUT,BOARD,ARGS,rom,ROOT
from play_cart1102 import capture
import probe_surom1085 as r
import test_cart1112 as ex
import loader_cart1102 as spi

def reference():
    base=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    base=base.replace('local m=emu.memType','''local m=emu.memType
local history={}
emu.addMemoryCallback(function(a,v)
 history[#history+1]=string.pack("<I2I2B",frame,a,v)
end,emu.callbackType.write,0x5000,0x5fff)''').replace(
        'out:write(png,table.concat(shots))','dump(m.nesMapperRam,1024);out:write("HISTORY",table.concat(history),png,table.concat(shots))')
    base=base.replace(' local dq=@SU@',' if frame>=2400 then emu.setInput({up=true},0);return end\n local dq=@SU@')
    saved=r.ROOT
    try:
        for name,frame in [('reference',2400),('following',2401)]:
            r.ROOT=OUT/name
            f=r.ROOT/'tests/nes-functional/play1102.lua'
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_text(base)
            capture('castle',frame,OUT=r.ROOT,rom=rom)
    finally:r.ROOT=saved
    data=(OUT/'reference/castle.trace').read_bytes()
    (OUT/'castle.trace').write_bytes(data.split(b'HISTORY')[0][:-1024]+b'\x89PNG'+data.split(b'\x89PNG',1)[1])

def scene(key):
    data=(OUT/'reference/castle.trace').read_bytes().split(b'HISTORY')[0]
    return ex.scene(key,OUT=OUT,exram=data[-1024:])

def gameplay():
    ex.gameplay('castle',scene=scene,ARGS=ARGS,OUT=OUT,name='ex5s')

def display():
    ex.display('castle',OUT=OUT,name='ex5s',edition=1113)

def extras():
    spi.loader('ex5s',OUT=OUT,CARTS=ARGS['CARTS'])
    spi.run('registers-ex5s',BOARD,'ex5s_tb',(spi.TESTS/'cart1113_tb.sv').read_text(),
            'nes_exrom_voyage1073 cart_nrom',OUT=OUT)

if __name__=='__main__':
    for action in sys.argv[1:] or ['extras','gameplay','display']:
        {'reference':reference,'extras':extras,'gameplay':gameplay,'display':display}[action]()
