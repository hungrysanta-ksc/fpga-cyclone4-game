"""120 s NTSC input replay. Record every frame, sample native NMI pairs for board replay."""
from play_cart1144 import OUT as PRIOR,ROOT,ref,script,Path,tempfile
from zlib import crc32
import sys
OUT=PRIOR.with_name('nes-cart1145')
CARTS={'uorb':(0x9d,18,13,0),'ux512':(0xad,19,13,0)}
GAMES={'hera':('uorb',0x06e0a647),'dq2':('ux512',0x154d6897)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
def conditions(key):
    end=500 if key=='hera' else 440
    return {'a':f'frame>220 and frame<{end} and frame%31<5' + (' or (frame>=870 and frame<876 or frame>=1020 and frame<1026 or frame>1350 and frame<3400 and frame%31<5)' if key=='dq2' else ''),
            'start':f'frame>140 and frame<{end} and frame%111<6',
            'up':'frame>=900 and frame<1020 and frame%30<6' if key=='dq2' else 'false',
            'b':'frame>=3400 and frame<3950 and frame%31<5' if key=='dq2' else 'false',
            'right':('frame>=1170 and frame<1260 and frame%30<6 or ' if key=='dq2' else '')+f'frame>{end+300} and frame%300<90 and frame>={3950 if key=="dq2" else 0}',
            'down':('frame>=1050 and frame<1170 and frame%30<6 or frame>=630 and frame<870 and frame%60>=30 and frame%60<36 or ' if key=='dq2' else '')+f'frame>{3950 if key=="dq2" else 800} and frame%300>200'}
def controls(lua,key):
    pad=','.join(k+'='+v for k,v in conditions(key).items())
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
  local a=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
  emu.addMemoryCallback(function(addr)
   if frame%60<2 and frame~=last then snap(addr);last=frame end
  end,emu.callbackType.exec,a,a)
 end
 if frame>=7212 then stats:close();out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    lua=lua.replace('local frame,',f'local stats=assert(io.open("{key}.stats","wb"));local writes=0\nlocal frame,').replace(' if (a&7)==0',' writes=writes+1\n if (a&7)==0')
    lua=lua[:lua.index(' local r=a&15')]+""" history[#history+1]=1
end,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(function() ram=ram+1 end,emu.callbackType.write,0x6000,0x7fff)
"""+lua[lua.index('emu.addEventCallback(function()'):]
    lua=lua.replace(' local s=emu.getState()', ' bank=emu.convertAddress(0x8000,m.nesMemory).address>>14;local s=emu.getState()')
    ref.ROOT=OUT
    with tempfile.TemporaryDirectory() as folder:
        stats=Path(folder)/'frames'
        (work/'play1102.lua').write_text(lua.replace(f'"{key}.stats"',f'"{stats.as_posix()}"'))
        path=Path(folder)/'uxrom.nes'
        data=bytearray(rom(key).read_bytes())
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
    for k in sys.argv[1:] or list(GAMES):capture(k)
