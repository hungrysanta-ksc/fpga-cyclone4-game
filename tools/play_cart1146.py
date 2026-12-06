"""120 s NTSC input replay. Record every frame, sample native NMI pairs for board replay."""
from play_cart1145 import OUT as PRIOR,ROOT,ref,script,Path,tempfile
from zlib import crc32
import sys
OUT=PRIOR.with_name('nes-cart1146')
CARTS={'ser32':(0xae,17,15,0),'cd11':(0xaf,17,17,1)}
GAMES={'yoshi':('ser32',0x2865f301),'shen':('cd11',0x0856abdb)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
def pulses(key):
    # NES bit, first frame, stop frame, period and active phase interval.
    return {'start':(8,220,500 if key=='yoshi' else 590,145,0,6),
            'a':(1,241,1300,41,0,5), 'right':(128,1301,7212,300,0,105),
            'down':(32,1301,7212,300,191,300), 'b':(2,1301,7212,81,0,8)}
def pad(game,frame):
    return sum(bit for bit,start,stop,period,a,b in pulses(game).values()
               if start<=frame<stop and a<=frame%period<b)
def controls(lua,key):
    pad=','.join(f'{k}=frame>={start} and frame<{stop} and frame%{p}>={a} and frame%{p}<{b}'
                 for k,(_,start,stop,p,a,b) in pulses(key).items())
    return lua[:lua.index('emu.addEventCallback(function()')]+'''emu.addEventCallback(function()
 emu.setInput({'''+pad+'''},0)
end,emu.eventType.inputPolled)
'''+lua[lua.index('local function dump'):]
def capture(key):
    work=OUT/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    script(OUT,9999)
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
 if frame>=7212 then stats:close();out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    lua=lua.replace('local frame,',f'local stats=assert(io.open("{key}.stats","wb"));local writes=0\nlocal frame,').replace(' if (a&7)==0',' writes=writes+1\n if (a&7)==0')
    lua=lua[:lua.index(' local r=a&15')]+""" history[#history+1]=1
 if @SU@ then
  if v>=128 then serial,bitcount=0,0;regs[1]=regs[1]|12
  else
   serial=serial|((v&1)<<bitcount);bitcount=bitcount+1
   if bitcount==5 then regs[1+((a>>13)&3)]=serial;serial,bitcount=0,0 end
  end
 else
  regs[1]=v;regs[2]=a
 end
end,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(function() ram=ram+1 end,emu.callbackType.write,0x6000,0x7fff)
"""+lua[lua.index('emu.addEventCallback(function()'):]
    lua=lua.replace(' local s=emu.getState()', ' bank=emu.convertAddress(0x8000,m.nesMemory).address>>14;regs[7]=emu.convertAddress(0,m.nesPpuMemory,emu.cpuType.nes).address>>12;regs[8]=emu.convertAddress(4096,m.nesPpuMemory,emu.cpuType.nes).address>>12;local s=emu.getState()')
    raw=rom(key).read_bytes()
    vectors=sorted({int.from_bytes(raw[i:i+2],'little') for i in range(16+32762,16+131072,32768)})
    lua=lua.replace('@VECTORS@',','.join(map(str,vectors)))
    ref.ROOT=OUT
    with tempfile.TemporaryDirectory() as folder:
        stats=Path(folder)/'frames'
        (work/'play1102.lua').write_text(lua.replace(f'"{key}.stats"',f'"{stats.as_posix()}"'))
        path=Path(folder)/'uxrom.nes'
        data=bytearray(rom(key).read_bytes())
        path.write_bytes(data)
        trace=ref.run_script('play-'+key,path,'play1102',OUT,disable_db=True,FRAME=30,HKROM='false',SU=str(key=='yoshi').lower(),BLANK_NMI='true')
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
    for k in sys.argv[1:] or list(GAMES):capture(k)
