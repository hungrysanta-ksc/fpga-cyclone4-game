"""Collect actual Taito writes, mask changes and screenshots for Bubble Bobble 2."""
from prepare_cart1129 import ROOT,Path,crc32,OUT as UX
from play_cart1102 import capture
import probe_surom1085 as ref
import sys

OUT=UX.with_name('nes-cart1133')
PRIOR=OUT.with_name('nes-cart1132')
CARTS={'t48':(0xa8,17,17,0)}
GAMES={'bubble':('t48',0xe97c51a4)}
def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes4').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def script(path,run=False,frame=0):
    lua=(ROOT/'tests/nes-functional/play1102.lua').read_text().replace('@SU@','false').replace('@HKROM@','false')
    lua=lua[:lua.index(' local dq=')]+""" if frame>=@END@ then emu.setInput({up=true},0);return end
 emu.setInput({start=frame>200 and frame<1100 and frame%101<5,a=frame>260 and frame%40<5,right=frame>1100},0)
""".replace('@END@',str(frame))+lua[lua.index('end,emu.eventType.inputPolled)'):]
    lua=lua[:lua.index(' bank=v')]+''' a=a&0xe003
 if a<=0x8001 then regs[7+(a&1)]=v
 elseif a<=0x8003 then regs[1+(a&1)]=(v*2)&255
 elseif a<=0xa003 then regs[3+(a&3)]=v
 elseif a==0xc000 then latch=255-v
 elseif a==0xc001 then bank=1
 elseif a==0xc002 then irq=1
 elseif a==0xc003 then irq=0
 elseif a==0xe000 then mir=(v>>6)&1 end
 history[#history+1]=string.pack('<I2I2B',frame,a,v)
'''+lua[lua.index('end,emu.callbackType.write,0x8000'):]
    lua=lua.replace('local shots={}', 'local shots,history={},{};mir=1')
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

def survey():
    script(OUT,True,9999)
    data=ref.run_script('display',rom('bubble'),'play1102',OUT)
    sig=b'\x89PNG\r\n\x1a\n'
    data,history=data.rsplit(b'BANKS48',1)
    (OUT/'writes.bin').write_bytes(history)
    head,*shots=data.split(sig)
    (OUT/'masks.txt').write_bytes(head)
    for i,img in enumerate(shots,1):(OUT/f'shot{i*150}.png').write_bytes(sig+img)

def play(frame,key='bubble'):
    for offset,p in enumerate((OUT,OUT/'following')):
        script(p,False,frame)
        capture(key,frame+offset,OUT=p,rom=lambda _:rom('bubble'))

def compare():
    import tempfile,json
    from PIL import Image
    import io
    script(OUT,True,9999)
    def shots(data):
        return [Image.open(io.BytesIO(b'\x89PNG'+p)).convert('RGB').tobytes()
                for p in data.rsplit(b'BANKS48',1)[0].split(b'\x89PNG')[1:]]
    baseline=shots((OUT/'display.trace').read_bytes())
    assert len(baseline)==18
    diff={}
    with tempfile.TemporaryDirectory() as tmp:
        for mapper in (33,48):
            d=bytearray(rom('bubble').read_bytes())
            if mapper==48:d[6:8]=bytes((0,0x30))
            target=Path(tmp)/'control.nes'
            target.write_bytes(d)
            control=shots(ref.run_script('control'+str(mapper),target,'play1102',OUT,disable_db=True))
            assert len(control)==18
            diff[mapper]=[150*i for i,(v,w) in enumerate(zip(baseline,control),1) if v!=w]
    print(diff)
    (OUT/'compare.json').write_text(json.dumps(diff))

if __name__=='__main__':
    if len(sys.argv)==1:survey()
    elif sys.argv[1]=='compare':compare()
    else:
        play(int(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else 'bubble')
