"""Use the physical MMC3 slot for reference captures after the fade."""
import probe_surom1085 as ref
from test_boards1313 import OUT, slot, rom
from prepare_boards1312 import REPO


def reference(OUT=OUT,*,advance=False):
    src=REPO/'tests/nes-functional'
    text=(src/'play1102.lua').read_text()
    init=(src/'star1108.lua').read_text().replace('2300','200').replace('0xffad','0xe5a2')
    init=init.replace('nesSaveRam,13072,1024','nesSaveRam,13072,math.min(8192,emu.getMemorySize(m.nesSaveRam))')
    init=init.replace('65535)-1','65535)-2').replace('emu.write(0x2001,0,','emu.write(0x2001,bits(5,5,255),')
    prefix='local src="'+''.join('\\%03d'%b for b in slot())+'"\n'
    text=text[:text.index(' local dq=')]+' emu.setInput({},0)\n'+text[text.index('end,emu.eventType.inputPolled)'):]
    text=text.replace('local function dump',prefix+init+'\nlocal function dump')
    text=text.replace('if frame<@FRAME@','if not initialized or frame<@FRAME@')
    text=text.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',"""
 out:write(png,'END_NMI')
 if frame>=800 then out:close();emu.stop(0) end""").replace('frame%150==0','false').replace('+400','+660')
    text=text.replace("initialized=true;init()", """initialized=true
   local ok,msg=pcall(init)
   if not ok then out:write(tostring(msg));out:close();emu.stop(0);return end""")
    text=text.replace("out:close();emu.stop(1)", "out:write('timeout ',tostring(initialized),' ',frame,' ',emu.getState()['cpu.pc']);out:close();emu.stop(0)")
    if advance:
        text=text.replace('emu.setInput({},0)','emu.setInput({a=frame>=410 and frame%37<6},0)')
        text=text.replace('frame>=800','frame>=2000').replace('+660','+1860')
    path=OUT/'tests/nes-functional'
    path.mkdir(parents=True,exist_ok=True)
    (path/'resume.lua').write_text(text)
    ref.ROOT=OUT
    raw=ref.run_script('resume',rom('dec'),'resume',OUT,disable_db=True,FRAME=202,HKROM='false',SU='false',BLANK_NMI='true')
    records=raw.split(b'END_NMI')
    assert len(records)==(1800 if advance else 600) and not records[-1],(len(records),raw[-96:])
    for n,data in enumerate(records[:-1],202):
        assert n==int(data.split(b' ',1)[0])
        (OUT/f'f{n}.trace').write_bytes(data)
        (OUT/f'f{n}.png').write_bytes(data[data.index(b'\x89PNG\r\n\x1a\n'):])


if __name__=='__main__':
    reference()
