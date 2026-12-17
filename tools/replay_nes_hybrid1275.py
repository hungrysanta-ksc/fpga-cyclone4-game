# SPDX-License-Identifier: MIT
"""Get unmodified game NMI snapshots, then replay the actual M4B PPU and collector."""
from stage_nes_hybrid1275 import BOARD,once
from play_cart1104 import GAMES,CARTS,rom
from test_cart1102 import seed, run
import loader_cart1102 as spi
from probe_mmc1_1063 import ROOT
import json,sys,tempfile,subprocess,shutil
from pathlib import Path

SAMPLES=(197,309,315,328,350,1440,1441)
def capture(root,mesen,n,following=False):
    path=rom('smb3')
    text=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    if n<1000:
        a=text.index('emu.addEventCallback(function()')
        b=text.index('end,emu.eventType.inputPolled)',a)
        text=text[:a]+'emu.addEventCallback(function() emu.setInput({start=false,a=false,b=false,right=false,left=false,up=false,down=false,select=false},0)\n'+text[b:]
    if following:
        text=once(text,'out:write(png,table.concat(shots));out:close();emu.stop(0)','out:write(png);out:close();done=true')
        text=once(text,'local function snap(a)','local done=false\nlocal function snap(a)\n if done then return end')
        text=once(text,' frame=frame+1',""" frame=frame+1
 if done then
  local img=assert(io.open(@OUT@..frame..'.png','wb'))
  img:write(emu.takeScreenshot());img:close()
  if frame>=@FRAME@+3 then emu.stop(0) end
 end""")
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        for k,v in dict(FRAME=n,HKROM='false',SU='false',WORLD1='true',BLANK_NMI='false',PICK='false',ADVANCE=0,OUT=json.dumps((wd/'events').as_posix())).items():
            text=text.replace('@'+k+'@',str(v))
        (wd/'probe.lua').write_text(text)
        with (root/('next.log' if following else 'mesen.log')).open('wb') as log:
            subprocess.run([mesen.resolve(),'--testRunner',wd/'probe.lua',path,'--timeout=120',
                            '--doNotSaveSettings','--nes.autoConfigureInput=false','--nes.port1.type=NesController',
                            '--debug.scriptWindow.allowIoOsAccess=true','--preferences.overrideSaveDataFolder=true',
                            '--preferences.saveDataFolder='+tmp],cwd=wd,stdout=log,stderr=subprocess.STDOUT,
                           timeout=140,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        data=(wd/'events').read_bytes()
        assert int(data.split(b' ',1)[0])==n
        if following:
            assert data==(root/'smb3.trace').read_bytes()[:len(data)]
            for i in range(1,4):
                shutil.copyfile(wd/f'events{n+i}.png',root/f'next{i}.png')
            return
        (root/'smb3.trace').write_bytes(data)
        print(n,len(seed('smb3',OUT=root)),flush=True)

def replay(root,n):
    def restore(key):
        state=seed(key,OUT=root)
        # Snapshot is taken *at* the NMI vector, after the CPU already saw
        # the falling edge. Restore T65 SS_2 bit 35 to the current /NMI pin.
        if state[5*8] & 0x10 and state[5*8+1] & 0x20:
            state[2*8+4]&=~8
        return state
    run('smb3',OUT=root,GAMES=GAMES,CARTS=CARTS,seed=restore,rom=rom,
        pins_only=n!=1440,buttons=0,record_trace=True)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    spi.run('replay-1275-smb3',root/'m4b','replay1106',tb,
         'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
         OUT=root,pins=root/'smb3-pins.txt')
    log=(root/'replay-1275-smb3-vsim.log').read_text(errors='replace')
    assert any(s.startswith('# CAPTURE ') and 'valid=1 errors=0000000 patcherr=00' in s for s in log.splitlines()),n
    print('PASS',n,flush=True)

if __name__=='__main__':
    out=Path(sys.argv[1]).resolve()
    for n in (list(map(int,sys.argv[4:])) or SAMPLES):
        root=out/str(n)
        if sys.argv[2]=='capture':
            shutil.copytree(BOARD,root/'m4b')
            capture(root,Path(sys.argv[3]),n)
        elif sys.argv[2]=='next':capture(root,Path(sys.argv[3]),n,True)
        elif sys.argv[2]=='run':replay(root,n)
        else:raise ValueError(sys.argv[2])
