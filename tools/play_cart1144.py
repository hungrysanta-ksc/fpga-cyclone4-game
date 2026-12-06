"""120 s NTSC input replay. Record every frame, sample native NMI pairs for board replay."""
from play_cart1143 import OUT as PRIOR,ROOT,rom as zrom,ref,script,Path,tempfile
from zlib import crc32
import sys
OUT=PRIOR.with_name('nes-cart1144')
CARTS={'fcgx':(0xab,18,18,1),'fcg':(0xac,17,17,1)}
GAMES={'dai':('fcgx',0x58b95757),'db':('fcg',0x5de78f74)}
def rom(key):
    if key=='z3':return zrom(key)
    return next(f for f in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
def capture(key):
    work=OUT/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    script(OUT,9999)
    lua=(work/'play1102.lua').read_text()
    lua=lua[:lua.index(' out:write(png,table.concat(shots)')]+""" out:write(png,'END_FIRST_NMI')
end
local last=-1
emu.addEventCallback(function()
 stats:write(string.format('%d %d %d %d %d %d %d %d\\n',frame,ctrl,mask,bank,mir,irq,#history,writes))
 history={};writes=0
 frame=frame+1
 if frame==30 then
  local a=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
  emu.addMemoryCallback(function(addr)
   if frame%60<2 and frame~=last then snap(addr);last=frame end
  end,emu.callbackType.exec,a,a)
 end
 if frame>=7212 then stats:close();out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    lua=lua.replace('local frame,',f'local stats=assert(io.open("{key}.stats","wb"));local writes=0\nlocal frame,').replace(' if (a&7)==0',' writes=writes+1\n if (a&7)==0')
    if key!='z3':lua=lua.replace('0x8000,0xffff','0x6000,0x7fff')
    ref.ROOT=OUT
    with tempfile.TemporaryDirectory() as folder:
        stats=Path(folder)/'frames'
        (work/'play1102.lua').write_text(lua.replace(f'"{key}.stats"',f'"{stats.as_posix()}"'))
        path=Path(folder)/'bandai.nes'
        data=bytearray(rom(key).read_bytes())
        data[6:11]=bytes([2,0x18,0x50,0,0x20] if key=='z3' else [0,0x18,0x40,0,0])
        path.write_bytes(data)
        trace=ref.run_script('play-'+key,path,'play1102',OUT,disable_db=True,FRAME=30,HKROM='false',SU='false',BLANK_NMI='false')
        (OUT/(key+'.stats')).write_bytes(stats.read_bytes())
    (OUT/'following').mkdir(exist_ok=True)
    from PIL import Image
    sheet=Image.new('RGB',(1280,1440))
    parts=trace.split(b'END_FIRST_NMI')
    assert not parts[-1] and len(parts)>1
    for part in parts[:-1]:
        n=int(part.split(b' ',1)[0])
        base=OUT/'following' if n%60 else OUT
        name=key+str(n//60)
        (base/(name+'.trace')).write_bytes(part)
        png=base/(name+'.png')
        png.write_bytes(part[part.index(b'\x89PNG'):])
        i=n//60-1
        if not n%60:sheet.paste(Image.open(png).resize((128,120)),(i%10*128,i//10*120))
    sheet.save(OUT/(key+'-sheet.png'))
    assert len((OUT/(key+'.stats')).read_bytes().splitlines())==7212
    print(key,len(trace),flush=True)
if __name__=='__main__':
    for k in sys.argv[1:] or ['dai','db','z3']:capture(k)
