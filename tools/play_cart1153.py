"""120 s NTSC input replay. Record every frame, sample native NMI pairs for board replay."""
from prepare_cart1152 import OUT as PRIOR
from play_cart1147 import ROOT,ref,Path,tempfile
from play_cart1136 import script
from nes_screen120 import record_reference
from zlib import crc32
import sys
OUT=PRIOR.with_name('nes-cart1153')
CARTS={'m5d':(0xb6,18,16,1)}
GAMES={'dq1':('m5d',0x203d91ac)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
def pulses(key):
    return {'start':(8,'frame>=90 and frame<570 and frame%123<6'),
            'a':(1,'frame>=200 and frame<630 and frame%38<5 or frame>=715 and frame<722 or frame>=1080 and frame<2095 and frame%38<5'),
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
def capture(key,*,nmi_offset=None,interval=60,limit=7212):
    OUT.mkdir(parents=True,exist_ok=True)
    work=OUT/'nmi/tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    script(OUT/'nmi','dqk',9999,False)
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
    lua=lua.replace("local ex={}","local ex={};local history={}").replace(" if a==0x5100", " ports:write(string.pack('<I2I2B',frame,a,v));history[#history+1]=1\n if a==0x5100").replace('write,0x5100,0x5fff','write,0x5000,0x7fff')
    lua=lua.replace(' if s[\'ppu.scanline\']<240 then return end',""" if s['ppu.scanline']<240 then return end
 states:write('FRAME ',frame,'\\n')
 for k,v in pairs(s) do
  if k:find('^mapper%.') or k:lower():find('irq') then states:write(k,'=',tostring(v),'\\n') end
 end
 for i=0,3 do states:write('page',i,'=',emu.convertAddress(0x8000+8192*i,m.nesMemory).address>>13,'\\n') end
 """)
    lua='local states=assert(io.open("@STATES@","wb"));local ports=assert(io.open("@PORTS@","wb"))\n'+lua
    raw=rom(key).read_bytes()
    # Read the NMI vector from the fixed end of PRG.
    end=16+raw[4]*16384
    assert not raw[6]&4 and len(raw)==end+raw[5]*8192
    if nmi_offset is not None:end=16+nmi_offset
    nmi=int.from_bytes(raw[end-6:end-4],'little')
    assert nmi>=0x8000
    lua=lua.replace('@VECTORS@',str(nmi)).replace('frame%60<2',f'frame%{interval}<2').replace('frame>=7212',f'frame>={limit}')
    ref.ROOT=OUT/'nmi'
    with tempfile.TemporaryDirectory() as folder:
        stats=Path(folder)/'frames'
        lua=lua.replace('@STATES@',(Path(folder)/'states').as_posix()).replace('@PORTS@',(Path(folder)/'ports').as_posix())
        (work/'play1102.lua').write_text(lua.replace(f'"{key}.stats"',f'"{stats.as_posix()}"'))
        path=Path(folder)/('dq1-1153-'+Path(folder).name+'.nes')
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
    assert len((OUT/(key+'.stats')).read_bytes().splitlines())==limit
    print(key,len(trace),flush=True)
def bank_trace():
    ref.ROOT=OUT/'nmi'
    lua='local out=assert(io.open(@OUT@,"wb"))\nlocal frame=0\nlocal bank=0\nlocal mask=0\nemu.addEventCallback(function()\n emu.setInput({start=frame>=90 and frame<570 and frame%123<6,a=frame>=200 and frame<630 and frame%38<5 or frame>=715 and frame<722 or frame>=1080 and frame<2095 and frame%38<5,down=(frame>=640 and frame<700 or frame>=745 and frame<830) and frame%30<5 or frame>=2260 and frame<2292 or frame>=2490 and frame<2580,right=frame>=840 and frame<1060 and frame%24<5 or frame>=2175 and frame<2223 or frame>=2320 and frame<2370 or frame>=2750 and frame<2880},0)\nend,emu.eventType.inputPolled)\n\nlocal function log(a,v)\n local s=emu.getState()\n out:write(string.format(\'%d %d %d %04x %d %d %02x %04x\\n\',frame,s[\'ppu.scanline\'],s[\'ppu.cycle\'],a,v,bank,mask,s[\'ppu.videoRamAddr\']))\nend\nemu.addMemoryCallback(function(a,v)\n if a==0x5127 or a==0x512b then bank=v end\n log(a,v)\nend,emu.callbackType.write,0x5100,0x5204)\nemu.addMemoryCallback(function(a,v)\n if a==0x2001 then mask=v end\n if a==0x2007 and frame>1200 and frame<1700 then log(a,v) end\nend,emu.callbackType.write,0x2000,0x2007)\nemu.addEventCallback(function()\n frame=frame+1\n if frame==2600 then out:close();emu.stop(0) end\nend,emu.eventType.endFrame)\n'
    (ref.ROOT/'tests/nes-functional/banks.lua').write_text(lua)
    ref.run_script('banks',rom('dq1'),'banks',OUT,disable_db=True)

if __name__=='__main__':
    if 'screen' in sys.argv:
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/('dq1-1153-'+Path(folder).name+'.nes')
            path.write_bytes(rom('dq1').read_bytes())
            lua=(OUT/'nmi/tests/nes-functional/play1102.lua').read_text()
            pad=lua[lua.index('emu.addEventCallback(function()'):lua.index('local function dump')]
            print(record_reference(OUT/'screen/dq1',path,pad))
    elif 'banks' in sys.argv:bank_trace()
    else:capture('dq1')
