"""Collect actual Taito writes, mask changes and screenshots for Don Doko Don 1 and 2."""
from prepare_cart1129 import ROOT,Path,crc32,OUT as UX
import probe_surom1085 as ref
import sys

OUT=UX.with_name('nes-cart1140')
PRIOR=OUT.with_name('nes-cart1139')
CARTS={'t48x':(0xa8,17,18,0),'t48':(0xa8,17,17,0)}
GAMES={'don':('t48x',0x6db7e711),'don2':('t48x',0xb04ece9e),'bubble':('t48',0xe97c51a4)}
def rom(key):
    return next(f for f in (Path.home()/('Downloads/nes4' if key=='bubble' else 'Downloads/nes5')).glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def script(path,key,run=False,frame=0):
    lua=(ROOT/'tests/nes-functional/play1102.lua').read_text().replace('@SU@','false').replace('@HKROM@','false')
    lua=lua[:lua.index(' local dq=')]+""" if frame>=@END@ then emu.setInput({up=true},0);return end
 emu.setInput({start=frame>200 and frame<810 and frame%101<5,a=frame>260 and frame%40<5,right=frame>810 and frame%100<45},0)
""".replace('@END@',str(frame))+lua[lua.index('end,emu.eventType.inputPolled)'):]
    lua=lua[:lua.index(' bank=v')]+''' history[#history+1]=string.pack('<I2I2B',frame,a&0xe003,v)
 a=a&0xe003
 if a<=0x8001 then regs[7+(a&1)]=v
 elseif a<=0x8003 then regs[1+(a&1)]=(v*2)&255
 elseif a<=0xa003 then regs[3+(a&3)]=v
 elseif a==0xc000 then latch=255-v
 elseif a==0xc001 then bank=1
 elseif a==0xc002 then irq=1
 elseif a==0xc003 then irq=0
 elseif a==0xe000 then mir=(v>>6)&1 end
'''+lua[lua.index('end,emu.callbackType.write,0x8000'):]
    lua=lua.replace('local shots={}', 'local shots,history={},{};mir=1')
    if key=='don':
        lua=lua.replace('frame<810','frame<780')
        lua=lua.replace(' a=a&0xe003',' if (a&0xa003)==0x8000 then mir=(v>>6)&1 end; a=a&0xa003')
    if run:
        lua=lua[:lua.index('local function dump')]+"""emu.addEventCallback(function()
 frame=frame+1
 if frame%30==0 then
  out:write(table.concat({frame,ctrl,mask,table.unpack(regs)},' '),'\\n')
  if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end
 end
 if frame>=2700 then out:write(table.concat(shots),"BANKS48",table.concat(history));out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    f=path/'tests/nes-functional/play1102.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(lua)
    ref.ROOT=path

def survey(key):
    script(OUT,key,True,9999)
    data=ref.run_script(key+'-display',rom(key),'play1102',OUT)
    sig=b'\x89PNG\r\n\x1a\n'
    data,history=data.rsplit(b'BANKS48',1)
    (OUT/(key+'-writes.bin')).write_bytes(history)
    head,*shots=data.split(sig)
    (OUT/(key+'-masks.txt')).write_bytes(head)
    for i,img in enumerate(shots,1):(OUT/f'{key}-shot{i*150}.png').write_bytes(sig+img)

def compare(key):
    import tempfile,json
    from PIL import Image
    import io
    script(OUT,key,True,9999)
    def shots(data):
        return [Image.open(io.BytesIO(b'\x89PNG'+p)).convert('RGB').tobytes()
                for p in data.rsplit(b'BANKS48',1)[0].split(b'\x89PNG')[1:]]
    baseline=shots((OUT/(key+'-display.trace')).read_bytes())
    assert len(baseline)==18
    diff={}
    with tempfile.TemporaryDirectory() as tmp:
        for mapper in (33,48):
            d=bytearray(rom(key).read_bytes())
            if mapper==48:d[6:8]=bytes((0,0x30))
            target=Path(tmp)/'control.nes'
            target.write_bytes(d)
            control=shots(ref.run_script(key+'-control'+str(mapper),target,'play1102',OUT,disable_db=True))
            assert len(control)==18
            diff[mapper]=[150*i for i,(v,w) in enumerate(zip(baseline,control),1) if v!=w]
    print(diff)
    (OUT/(key+'-compare.json')).write_text(json.dumps(diff))

def play(key,frame):
    script(OUT,key,False,frame)
    text=(OUT/'tests/nes-functional/play1102.lua').read_text()
    # Keep the checkpoint and the following picture in the same boot.
    # Independent runs can diverge before Round 1.
    text=text.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',"""
 if frame==@FRAME@ then
  out:write(png,'END_FIRST_NMI')
 else
  out:write(png);out:close();emu.stop(0)
 end""")
    text=text.replace(' if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end','')
    ref.ROOT=OUT
    file=OUT/'tests/nes-functional/play1102.lua'
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(text)
    raw=ref.run_script(key+'-raw',rom(key),'play1102',OUT,disable_db=False,
                       FRAME=frame,HKROM='false',SU='false',BLANK_NMI='false')
    first,second=raw.split(b'END_FIRST_NMI')
    for i,data in enumerate((first,second)):
        path=OUT/'following' if i else OUT
        path.mkdir(exist_ok=True)
        assert data.startswith(f'{frame+i} '.encode())
        print(key,data.split(b'\n',1)[0])
        (path/(key+'.trace')).write_bytes(data)
        (path/(key+'.png')).write_bytes(data[data.index(b'\x89PNG\r\n\x1a\n'):])
if __name__=='__main__':
    if len(sys.argv)==1:
        for key,frame in [('don',935),('don2',1050)]:
            survey(key)
            compare(key)
            play(key,frame)
    for arg in sys.argv[1:]:
        k,n=arg.split('=')
        play(k,int(n))
