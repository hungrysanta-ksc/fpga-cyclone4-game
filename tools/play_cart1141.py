from pathlib import Path
from zlib import crc32
from play_cart1140 import ROOT,OUT as PRIOR,rom,GAMES,CARTS,ref,script
import sys
from shutil import copyfile,copytree
OUT=PRIOR.with_name('nes-cart1141')
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)
def route():
    script(OUT,'don',True,9999)
    lua=OUT/'tests/nes-functional/play1102.lua'
    s=lua.read_text().replace('frame%150','frame%90').replace('frame>=2700','frame>=7200').replace('frame>260 and frame%40<5','frame>260 and frame<580 and frame%40<5').replace('right=frame>810 and frame%100<45','right=false')
    lua.write_text(s)
    data=ref.run_script('route',rom('don'),'play1102',OUT)
    sig=bytes.fromhex('89504e470d0a1a0a')
    head,*shots=data.split(sig)
    (OUT/'route.txt').write_bytes(head)
    for i,img in enumerate(shots,1):(OUT/f'route{i*90}.png').write_bytes(sig+img.split(b'BANKS48')[0])



def play(key,frame):
    script(OUT,'don',False,frame)
    text=(OUT/'tests/nes-functional/play1102.lua').read_text()
    text=text.replace('frame>260 and frame%40<5','frame>260 and frame<580 and frame%40<5').replace('right=frame>810 and frame%100<45','right=false')
    text=text.replace(' if (a&7)==0 then', ''' if frame==@FRAME@ and (a&7)<=1 then
  local s=emu.getState()
  history[#history+1]=string.format('%d %d %04x %02x\\n',s['ppu.scanline'],s['ppu.cycle'],a,v)
 end
 if (a&7)==0 then''').replace(" history[#history+1]=string.pack('<I2I2B',frame,a&0xe003,v)",'')
    # Keep the checkpoint and the following picture in the same boot.
    # Independent runs can diverge before Round 1.
    text=text.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)',"""
 if frame==@FRAME@ then
  out:write(png,'END_FIRST_NMI')
 else
  out:write(png,'WRITES',table.concat(history));out:close();emu.stop(0)
 end""")
    text=text.replace(' if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end','')
    ref.ROOT=OUT
    file=OUT/'tests/nes-functional/play1102.lua'
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(text)
    raw=ref.run_script(key+'-raw',rom('don'),'play1102',OUT,disable_db=False,
                       FRAME=frame,HKROM='false',SU='false',BLANK_NMI='false')
    raw,history=raw.rsplit(b'WRITES',1)
    (OUT/(key+'-ppu.txt')).write_bytes(history)
    first,second=raw.split(b'END_FIRST_NMI')
    for i,data in enumerate((first,second)):
        path=OUT/'following' if i else OUT
        path.mkdir(exist_ok=True)
        assert data.startswith(f'{frame+i} '.encode())
        print(key,data.split(b'\n',1)[0])
        (path/(key+'.trace')).write_bytes(data)
        (path/(key+'.png')).write_bytes(data[data.index(b'\x89PNG\r\n\x1a\n'):])

if __name__=='__main__':
    route()
    for k,n in [('entry',630),('over',3330),('endgame',7110)]:play(k,n)
