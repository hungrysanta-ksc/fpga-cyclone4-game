"""120 s NTSC input replay. Record every frame, sample native NMI pairs for board replay."""
from prepare_cart1158 import OUT as PRIOR
from play_cart1147 import ROOT,ref,Path,tempfile
from play_cart1136 import script
from nes_screen120 import record_reference
from zlib import crc32
import sys
OUT=PRIOR.with_name('nes-cart1159')
CARTS={'su':(0x8f,19,13,1)}
GAMES={'jesus':('su',0x7b93a2a4)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
def pulses(key):
    return {'start':(8,'frame>=90 and frame<570 and frame%123<6'),
            'a':(1,'frame>=200 and frame<630 and frame%38<5 or frame>=715 and frame<722 or frame>=1080 and frame<7180 and frame%38<5'),
            'down':(32,'(frame>=640 and frame<700 or frame>=745 and frame<830) and frame%30<5 or frame>=2260 and frame<2292 or frame>=2490 and frame<2580'),
            'right':(128,'frame>=840 and frame<1060 and frame%24<5 or frame>=2175 and frame<2223 or frame>=2320 and frame<2370 or frame>=2750 and frame<2880')}
def pad(game,frame):
    return sum(bit for bit,cond in pulses(game).values() if eval(cond,{'__builtins__':{},'frame':frame}))
def controls(lua,key):
    pad=','.join(f'{k}={cond}' for k,(_,cond) in pulses(key).items())
    return lua[:lua.index('emu.addEventCallback(function()')]+'''emu.addEventCallback(function()
 emu.setInput({'''+pad+'''},0)
end,emu.eventType.inputPolled)
'''+lua[lua.index('local function dump'):]
def capture(key):
    OUT.mkdir(parents=True,exist_ok=True)
    work=OUT/'nmi/tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    script(OUT/'nmi','herc',9999,False)
    lua=controls((work/'play1102.lua').read_text(),key)
    lua=lua[:lua.index(' out:write(png,table.concat(shots)')]+""" out:write(png,'END_FIRST_NMI')
end
local last=-1
emu.addEventCallback(function()
 stats:write(string.format('%d %d %d %d %d %d %d %d\\n',frame,ctrl,mask,bank,mir,irq,#history,writes))
 history={};writes=0
 frame=frame+1
 if frame==30 then
  for _,a in ipairs({@VECTORS@}) do
  emu.addMemoryCallback(function(addr)
   if frame%60<2 and frame~=last then snap(addr);last=frame end
  end,emu.callbackType.exec,a,a)
  end
 end
 if frame>=7212 then states:close();ports:close();stats:close();out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    lua=lua.replace('local frame,',f'local stats=assert(io.open("{key}.stats","wb"));local writes=0\nlocal frame,').replace(' if (a&7)==0',' writes=writes+1\n if (a&7)==0')
    lua=lua.replace('local serial,','local history={}\nlocal serial,').replace(' bank=v', " ports:write(string.pack('<I2I2B',frame,a,v));history[#history+1]=1\n bank=v")
    lua=lua.replace(' if s[\'ppu.scanline\']<240 then return end',""" if s['ppu.scanline']<240 then return end
 states:write('FRAME ',frame,'\\n')
 for k,v in pairs(s) do
  if k:find('^mapper%.') or k:lower():find('irq') then states:write(k,'=',tostring(v),'\\n') end
 end
 for i=0,3 do states:write('page',i,'=',emu.convertAddress(0x8000+8192*i,m.nesMemory).address>>13,'\\n') end
 """)
    lua='local states=assert(io.open("@STATES@","wb"));local ports=assert(io.open("@PORTS@","wb"))\n'+lua
    raw=rom(key).read_bytes()
    # MMC1 can expose either 256 KiB half at the interrupt vector.
    end=16+raw[4]*16384
    assert not raw[6]&4 and len(raw)==end+raw[5]*8192
    nmi=int.from_bytes(raw[end-6:end-4],'little')
    assert nmi>=0x8000
    lower=int.from_bytes(raw[16+0x40000-6:16+0x40000-4],'little')
    assert lower>=0x8000
    lua=lua.replace('@VECTORS@',','.join(map(str,sorted({nmi,lower}))))
    ref.ROOT=OUT/'nmi'
    with tempfile.TemporaryDirectory() as folder:
        stats=Path(folder)/'frames'
        lua=lua.replace('@STATES@',(Path(folder)/'states').as_posix()).replace('@PORTS@',(Path(folder)/'ports').as_posix())
        (work/'play1102.lua').write_text(lua.replace(f'"{key}.stats"',f'"{stats.as_posix()}"'))
        path=Path(folder)/('jesus-1159-'+Path(folder).name+'.nes')
        path.write_bytes(raw)
        trace=ref.run_script('play-'+key,path,'play1102',OUT/'nmi',disable_db=True,FRAME=30,HKROM='false',SU='true',BLANK_NMI='true')
        for tag in ('states','ports'):(OUT/(key+'.'+tag)).write_bytes((Path(folder)/tag).read_bytes())
        (OUT/(key+'.stats')).write_bytes(stats.read_bytes())
    (OUT/('play-'+key+'.trace')).write_bytes(trace)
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

ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)
if __name__=='__main__':
    if 'screen' in sys.argv:
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/('jesus-1159-'+Path(folder).name+'.nes')
            path.write_bytes(rom('jesus').read_bytes())
            lua=(OUT/'nmi/tests/nes-functional/play1102.lua').read_text()
            pad=lua[lua.index('emu.addEventCallback(function()'):lua.index('local function dump')]
            print(record_reference(OUT/'screen/jesus',path,pad))
    else:capture('jesus')
