# SPDX-License-Identifier: MIT
"""Check the supplied VRC6 HUD from slot 1B through the recorded 0391 timer."""
from scenes1458 import P,OUT,change
from nes_library1458 import rom,save
import json,struct,zlib,sys,shutil
from unittest.mock import patch
import probe_surom1085 as ref
from test_cart1102 import run
from plan_cart1106 import fields
import loader_cart1102 as spi

GAME=rom(0x871fd397)
SRC=P/'nes-cart1092/route-vrc6/inputs'

def load():
    data=save(0x871fd397,1,4).read_bytes()
    assert zlib.crc32(GAME.read_bytes())==0x871fd397
    assert struct.unpack('<9I',data[:36])==(0x5353454e,1,0x871fd397,393216,1,21264,4,zlib.crc32(data[36:]),zlib.crc32(data[:32]))
    return data[36:]

def observe():
    data=load()
    assert data[10]==0x48
    src=(ref.ROOT/'tests/nes-functional/vrc6_slot1079.lua').read_text()
    src=src.replace('local src=assert(io.open(@SLOT@,"rb")):read("*a")','local src=(@SLOT@):gsub("..",function(pair)return string.char(tonumber(pair,16))end)')
    src=src.replace('@TRACE@,"w"','@OUT@,"wb"').replace('65535)-2','65535)-1')
    src=src.replace('pending=false; init();field=0;','pending=false;local ok,err=pcall(init);if not ok then log:write(err);log:close();emu.stop(1);return end;field=0;')
    src=src.split(' local p=emu.getScreenBuffer()')[0]+r'''
 if field==2 then first=emu.takeScreenshot() end
 if field==349 then at_timer=emu.takeScreenshot() end
 if field==360 then log:write(first,at_timer);log:close();emu.stop(0);return end
 field=field+1
end,emu.eventType.endFrame)
emu.addMemoryCallback(function(a,v)
 if field>=0 and (a&7)~=7 then
     local st=emu.getState()
     local y=st['ppu.scanline']
     if y>=0 and y<240 then log:write(field,' ',y,' ',st['ppu.cycle'],' ',a&7,' ',v,'\n') end
 end
end,emu.callbackType.write,0x2000,0x3fff)
'''
    f=OUT/'tests/nes-functional/akuma.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(src)
    with patch.object(ref,'ROOT',OUT):
        raw=ref.run_script('akumapc',GAME,'akuma',OUT,SLOT=json.dumps(data.hex()),UP='false')
    cut=raw.index(b'\x89PNG')
    split=raw.index(b'\x89PNG',cut+4)
    (OUT/'akuma.png').write_bytes(raw[cut:split])
    (OUT/'akuma349.png').write_bytes(raw[split:])
    from PIL import Image
    pictures=[]
    for fn in ('akuma.png','akuma349.png'):
        with Image.open(OUT/fn) as p:
            pictures.append(p.convert('RGB').crop((0,54,256,240)).tobytes())
    assert pictures[0]==pictures[1]
    frames={}
    for line in raw[:cut].splitlines():
        i,y,dot,reg,value=map(int,line.split())
        frames.setdefault(i,[]).append((y,dot,reg,value))
    pattern=[(53,6,0x28),(53,6,0xc0),(53,5,0),(53,5,0),(53,0,0xb0)]
    for i in range(2,360):
        assert [(y,r,v) for y,x,r,v in frames[i]]==pattern
    report=dict(first=2,last=359,consistent_fields=358,actions=pattern,
                timer_0391_field=349,timer_0391_writes=frames[349],changed_playfield_pixels_2_349=0)
    (OUT/'akuma-pc.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report,flush=True)

def restore():
    data=load()
    root=OUT/'vrc6'
    shutil.copytree(SRC,root,dirs_exist_ok=True)
    def adapt(tb):
        tb=change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");',
            'if($isunknown(resume_fetch[0]))$fatal(1,"unknown fetch");')
        # This board uses the pre-cart-ready core wrapper. The ROM bus
        # monitor still compares every sampled CPU and PPU read.
        tb=change(tb,'.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),','')
        # VRC6 shifts each verified byte directly into the shared word
        # register. A parallel assignment alone omits RAM and palette data.
        tb=change(tb,' nes_probe core(',''' bit push;
 logic [7:0] restore_byte;
 always @(negedge clk)begin
   push=rnw && reply_delay>=2 && reply_delay<=9;
   if(push)restore_byte=get[8*(9-reply_delay)+:8];
 end
 nes_probe core(.state_push(push),.state_byte(restore_byte),''')
        tb=change(tb,'reply_delay=1+(idx%7);','reply_delay=10+(idx%7);')
        tb=change(tb,'.stream_read(get)', '.stream_read(put)')
        tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
        (OUT/'akuma.sv').write_text(tb)
        return tb
    dest=OUT/'akuma-pins.txt'
    if not dest.exists():
        run('akuma',OUT=OUT,GAMES={'akuma':('vrc6',0x871fd397)},CARTS={'vrc6':(0x8d,18,17,0)},
            seed=lambda _:data,rom=lambda _:GAME,buttons=0,adapt=adapt,pins_only=True,record_trace=True)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    modules='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    spi.run('replay-1458-akuma',root,'replay1106',tb,modules,OUT=OUT,pins=dest)
    parts=fields('akuma',OUT=OUT,edition=1458)
    print('akuma',list(map(len,parts)),flush=True)
    assert parts[0] and len(parts[1])==224

if __name__=='__main__':
    if '--rtl' in sys.argv:restore()
    else:observe()
