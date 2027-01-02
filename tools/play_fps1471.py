# SPDX-License-Identifier: MIT
"""Replay the VRC6 quicksave and capture an SH2 map NMI in Mesen."""
from board_fps1471 import OUT,REPO
from nes_library1458 import rom,save
from unittest.mock import patch
import probe_surom1085 as ref
import play_boards1339 as fire
import sys,json,struct

def akuma(action='up'):
    data=save(0x871fd397,1,4).read_bytes()[36:]
    assert len(data)==21264
    src=(REPO/'tests/nes-functional/vrc6_slot1079.lua').read_text()
    src=src.replace('local src=assert(io.open(@SLOT@,"rb")):read("*a")','local src=(@SLOT@):gsub("..",function(pair)return string.char(tonumber(pair,16))end)')
    src=src.replace('@TRACE@,"w"','@OUT@,"wb"').replace('65535)-2','65535)-1')
    if action=='climb':
        src=src.replace('up=@UP@ and field>=2','up=field>=20 and field<200,right=field>=180')
    elif action=='cross':
        src=src.replace('up=@UP@ and field>=2','up=field>=4 and field<170,right=field>=6')
    src=src.split(' local p=emu.getScreenBuffer()')[0]+r'''
 local b={}
 for i=0,255 do b[#b+1]=string.char(emu.read(i,emu.memType.nesSpriteRam)) end
 local im=""
 if field%10==0 then im=emu.takeScreenshot() end
 log:write(table.concat(b),string.pack('<I4',#im),im)
 field=field+1
 if field==810 then log:close();emu.stop(0) end
end,emu.eventType.endFrame)
'''
    if action.startswith('stairs'):
        n=int(action[6:])
        src=src.replace('up=@UP@ and field>=2',f'up=field>={n+6} and field<164,right=(field>=4 and field<{n+4}) or (field>=165 and field<236)')
    if action.startswith('left'):
        n=int(action[4:])
        src=src.replace('up=@UP@ and field>=2',f'up=field>={n+6} and field<162,left=field>=4 and field<{n+4},right=field>=164 and field<204')
    root=OUT/action
    f=root/'tests/nes-functional/akuma.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(src)
    with patch.object(ref,'ROOT',root):
        raw=ref.run_script('akuma',rom(0x871fd397),'akuma',root,SLOT=json.dumps(data.hex()),UP='true' if action=='up' else 'false')
    pos=0; frames=[]
    for i in range(810):
        frames.append(raw[pos:pos+256])
        size,=struct.unpack_from('<I',raw,pos+256)
        pos+=260
        if size:(root/f'{i}.png').write_bytes(raw[pos:pos+size])
        pos+=size
    assert pos==len(raw)
    (root/'oam.bin').write_bytes(b''.join(frames))


if __name__=='__main__':
    for key in sys.argv[1:]:
        if not key.isdigit():akuma(key)
        else:
            with patch.multiple(fire,CAP=OUT/key,FRAMES={'fire14':int(key)},rom=lambda _:rom(0x680b27f3)):
                fire.capture('fire14')
