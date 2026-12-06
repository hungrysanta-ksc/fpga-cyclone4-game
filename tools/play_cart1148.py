"""120 s NTSC input replay. Record every frame, sample native NMI pairs for board replay."""
from play_cart1147 import OUT as PRIOR,ROOT,ref,script,Path,tempfile
from zlib import crc32
import sys
OUT=PRIOR.with_name('nes-cart1148')
CARTS={'v23s':(0xb1,17,17,0),'v23l':(0xb2,18,18,0)}
GAMES={'crisis':('v23s',0x1a7f5026),'tiny':('v23l',0x585a0024),'paro':('v23s',0xec8aeffc)}
def rom(key):
    return next(f for f in (Path.home()/('Downloads/nes5' if key=='paro' else 'Downloads/nes6')).glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
def pulses(key):
    return {'start':(8,170,600 if key=='crisis' else 800,137,0,6),'right':(128,870,7212,260,0,115),
            'b':(2,820,7212,16,0,7),'a':(1,240,7212,49,0,8)}
def pad(game,frame,*,pulses=pulses):
    return sum(bit for bit,start,stop,period,a,b in pulses(game).values()
               if start<=frame<stop and a<=frame%period<b)
def controls(lua,key,*,pulses=pulses):
    pad=','.join(f'{k}=frame>={start} and frame<{stop} and frame%{p}>={a} and frame%{p}<{b}'
                 for k,(_,start,stop,p,a,b) in pulses(key).items())
    return lua[:lua.index('emu.addEventCallback(function()')]+'''emu.addEventCallback(function()
 emu.setInput({'''+pad+'''},0)
end,emu.eventType.inputPolled)
'''+lua[lua.index('local function dump'):]
def capture(key,*,OUT=OUT,controls=controls,rom=rom,mirror_mask=10,vrc7=False):
    work=OUT/'nmi/tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    script(OUT/'nmi',9999)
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
    lua=lua[:lua.index(' local r=a&15')]+""" history[#history+1]=1
 ports:write(string.pack('<I2I2B',frame,a,v))
 if a>>12==9 and (a&10)==0 then mir=v&3 end
end,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(function(a,v) ram=ram+1;ports:write(string.pack("<I2I2B",frame,a,v)) end,emu.callbackType.write,0x6000,0x7fff)
"""+lua[lua.index('emu.addEventCallback(function()'):]
    lua=lua.replace('(a&10)==0',f'(a&{mirror_mask})==0')
    lua=lua.replace(' local s=emu.getState()', ' bank=emu.convertAddress(0x8000,m.nesMemory).address>>14;local s=emu.getState()')
    lua=lua.replace(' if s[\'ppu.scanline\']<240 then return end',""" if s['ppu.scanline']<240 then return end
 states:write('FRAME ',frame,'\\n')
 for k,v in pairs(s) do
  if k:find('^mapper%.') or k:lower():find('irq') then states:write(k,'=',tostring(v),'\\n') end
 end
 for i=0,7 do regs[i+1]=(s['mapper.loCHRRegs'..i]|(s['mapper.hiCHRRegs'..i]<<4))&255 end
 """)
    lua='local states=assert(io.open("@STATES@","wb"));local ports=assert(io.open("@PORTS@","wb"))\n'+lua
    if vrc7:
        lua=lua.replace(" for k,v in pairs(s) do", " for i=0,3 do states:write('mapper.page',i,'=',emu.convertAddress(0x8000+8192*i,m.nesMemory).address>>13,'\\n') end\n for k,v in pairs(s) do")
        lua=lua.replace('a>>12==9 and (a&8)==0','a>>12==14 and (a&8)==0')
        lua=lua.replace("(s['mapper.loCHRRegs'..i]|(s['mapper.hiCHRRegs'..i]<<4))&255","s['mapper.chrMemoryOffset'..(4*i)]>>10")
    raw=rom(key).read_bytes()
    # All target boards have a fixed final PRG page followed by CHR ROM.
    end=16+raw[4]*16384
    assert not raw[6]&4 and len(raw)==end+raw[5]*8192
    nmi=int.from_bytes(raw[end-6:end-4],'little')
    assert nmi>=0x8000
    lua=lua.replace('@VECTORS@',str(nmi))
    ref.ROOT=OUT/'nmi'
    with tempfile.TemporaryDirectory() as folder:
        stats=Path(folder)/'frames'
        lua=lua.replace('@STATES@',(Path(folder)/'states').as_posix()).replace('@PORTS@',(Path(folder)/'ports').as_posix())
        (work/'play1102.lua').write_text(lua.replace(f'"{key}.stats"',f'"{stats.as_posix()}"'))
        path=Path(folder)/'uxrom.nes'
        path.write_bytes(raw)
        trace=ref.run_script('play-'+key,path,'play1102',OUT/'nmi',disable_db=True,FRAME=30,HKROM='false',SU='false',BLANK_NMI='true')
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
if __name__=='__main__':
    for k in sys.argv[1:] or list(GAMES):capture(k)
