"""120 s NTSC input replay. Record every frame, sample native NMI pairs for board replay."""
from play_cart1146 import OUT as PRIOR,ROOT,ref,script,Path,tempfile
from zlib import crc32
import sys
OUT=PRIOR.with_name('nes-cart1147')
CARTS={'ax256':(0xb0,18,13,0)}
GAMES={'rash':('ax256',0x0500bfbf)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes5').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
def pulses(key):
    return {'start':(8,1200,1930,139,0,6),'right':(128,1600,7212,290,0,220),
            'b':(2,1601,7212,26,0,7),'a':(1,1601,7212,113,0,8)}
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
 regs[1]=v;regs[2]=a;mir=(v>>4)&1
end,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(function() ram=ram+1 end,emu.callbackType.write,0x6000,0x7fff)
"""+lua[lua.index('emu.addEventCallback(function()'):]
    lua=lua.replace(' local s=emu.getState()', ' bank=emu.convertAddress(0x8000,m.nesMemory).address>>14;local s=emu.getState()')
    raw=rom(key).read_bytes()
    vectors=sorted({int.from_bytes(raw[i:i+2],'little') for i in range(16+32762,len(raw),32768)})
    lua=lua.replace('@VECTORS@',','.join(map(str,vectors)))
    ref.ROOT=OUT
    with tempfile.TemporaryDirectory() as folder:
        stats=Path(folder)/'frames'
        (work/'play1102.lua').write_text(lua.replace(f'"{key}.stats"',f'"{stats.as_posix()}"'))
        path=Path(folder)/'uxrom.nes'
        data=bytearray(rom(key).read_bytes())
        path.write_bytes(data)
        trace=ref.run_script('play-'+key,path,'play1102',OUT,disable_db=True,FRAME=30,HKROM='false',SU='false',BLANK_NMI='true')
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
def compare_latches():
    import struct,json
    work=OUT/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    script(OUT,9999)
    lua=controls((work/'play1102.lua').read_text(),'rash')
    inputs=lua[lua.index('emu.addEventCallback(function()'):lua.index('local function dump')]
    (work/'ax1147.lua').write_text('''local out=assert(io.open(@OUT@,"wb"))
local frame=0
'''+inputs+'''
emu.addMemoryCallback(function(a,v)
 out:write(string.pack('<I2I2B',frame,a,v))
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 out:write(string.pack('<I2I2B',frame,0,emu.convertAddress(0x8000,emu.memType.nesMemory).address>>15))
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
''')
    ref.ROOT=OUT
    report={}
    for name,path in [('jp',rom('rash')),('kr',next((Path.home()/'Downloads/test').glob('Battletoads*nes')))]:
        raw=path.read_bytes()
        assert crc32(raw)==(0x0500bfbf if name=='jp' else 0xca40be7e)
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/'ax.nes';f.write_bytes(raw)
            events=ref.run_script('banks-'+name,f,'ax1147',OUT,disable_db=True)
        mask=(len(raw)-16)//32768-1
        bank=screen=frames=writes=diff=flips=0
        pages=set()
        for frame,addr,data in struct.iter_unpack('<HHB',events):
            assert frame==frames
            if addr==0:
                assert data==bank,(frame,bank,data)
                frames+=1
                continue
            assert addr>=32768
            old=raw[16+bank*32768+addr-32768]
            diff+=int((data & (mask|16) & ~old)!=0)
            bank=data&mask
            pages.add(bank)
            flips+=int(screen!=(data&16))
            screen=data&16
            writes+=1
        assert frames==7212 and writes
        report[name]=dict(frames=frames,writes=writes,pages=sorted(pages),screen_changes=flips,
                          differing_if_and=diff)
    (OUT/'banks.json').write_text(json.dumps(report,indent=2))
    print(report,flush=True)

if __name__=='__main__':
    if sys.argv[1:]==['banks']:compare_latches();sys.exit()
    for k in sys.argv[1:] or list(GAMES):capture(k)
