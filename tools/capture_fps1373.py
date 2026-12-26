# SPDX-License-Identifier: MIT
"""Sample unassisted KURO7 NMIs. Private snapshots stay outside the repository."""
from prepare_fps1372 import OUT as OLD,REPO
OUT=OLD.parent/'nes-window1373'
import probe_surom1085 as r
from play_boards1348 import rom,GAMES,seed
from unittest.mock import patch
from zlib import crc32
import struct,json

def state(key):
    s=seed(key,OUT=OUT/'capture')
    assert s[41]&0x20 and s[40]&16
    s[20]&=~8
    del s[4880:8976]
    s[4:8]=(4292).to_bytes(4,'little')
    return s

if __name__=='__main__':
    dest=OUT/'capture'
    script=dest/'tests/nes-functional/play1102.lua'
    script.parent.mkdir(exist_ok=True,parents=True)
    s=(REPO/'tests/nes-functional/play1102.lua').read_text()
    s=s[:s.index(' local dq=')]+' emu.setInput({},0)\n'+s[s.index('end,emu.eventType.inputPolled)'):]
    s=s.replace('if frame<@FRAME@','if frame<780 or frame>885')
    s=s.replace('out:write(png,table.concat(shots));out:close();emu.stop(0)','out:write(string.pack("<I4",#png),png)')
    s=s.replace('if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end','').replace('if frame==@FRAME@','if frame==775').replace('if frame>@FRAME@+400 then out:close();emu.stop(1)','if frame>886 then out:close();emu.stop(0)')
    s=s.replace('frame=frame+1','''frame=frame+1
 if frame>=780 then emu.log('MASK '..frame..' '..mask) end''')
    script.write_text(s)
    assert crc32(rom('kuro').read_bytes())==GAMES['kuro'][1]
    with patch.object(r,'ROOT',dest):
        data=r.run_script('no-input',rom('kuro'),'play1102',dest,SU='false',HKROM='false',BLANK_NMI='false')
    i=0
    while i<len(data):
        k=i
        e=data.index(b'\n',i)
        meta=list(map(int,data[i:e].split()))
        name=f'u{meta[0]}'
        i=e+1+4384
        for _ in range(3):i+=4+struct.unpack_from('<I',data,i)[0]
        n=struct.unpack_from('<I',data,i)[0]
        png=data[i+4:i+4+n]
        (dest/(name+'.trace')).write_bytes(data[k:i]+png)
        (dest/(name+'.png')).write_bytes(png)
        i+=4+n
        print(name,meta[17:19],meta[19:25],len(set(data[e+2049:e+3009])),len(state(name)))
