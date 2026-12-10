"""Capture real FME-7 bank writes and the first stage at consecutive NMIs."""
from prepare_cart1124 import *
import probe_surom1085 as ref
import sys

FRAME=1600
def capture(frame=FRAME):
    lua=(ROOT/'tests/nes-functional/fme1103.lua').read_text()
    lua=lua[:lua.index(' emu.setInput')]+''' if frame>=@BASE@ then emu.setInput({up=true},0);return end
 emu.setInput({start=frame>60 and frame<950 and frame%101<5,
   right=frame>950 and frame%140<80,a=frame>950 and frame%73<18,b=frame>950 and frame%17<5},0)
'''+lua[lua.index('end,emu.eventType.inputPolled)'):]
    lua=lua.replace('local m=emu.memType','local m=emu.memType\nlocal history={}')
    lua=lua.replace('regs[cmd+1]=v;', 'history[#history+1]=string.pack("<I2BB",frame,cmd,v);regs[cmd+1]=v;')
    lua=lua.replace('out:write(emu.takeScreenshot(),table.concat(shots))','out:write(emu.takeScreenshot(),table.concat(shots),"FMELOG",table.concat(history))')
    previous=ref.ROOT
    try:
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            script=path/'tests/nes-functional/bat.lua'
            script.parent.mkdir(parents=True,exist_ok=True)
            script.write_text(lua)
            ref.ROOT=path
            data=ref.run_script('bat',rom('bat'),'bat',path,FRAME=n,BASE=frame)
            sig=b'\x89PNG\r\n\x1a\n'
            head,*shots=data.split(b'FMELOG')[0].split(sig)
            print(head.split(b'\n',2)[:2],len(head.split(b'\n',2)[-1]),len(shots))
            assert shots and not head.startswith(b'NO_MATCH')
            for i,s in enumerate(shots):(path/('bat'+(str(i) if i else '')+'.png')).write_bytes(sig+s)
    finally:ref.ROOT=previous

def header_control():
    # Match the unmodified iNES image without database-based board corrections.
    path=OUT/'header-only'
    script=path/'tests/nes-functional/bat.lua'
    script.parent.mkdir(parents=True,exist_ok=True)
    src=(OUT/'tests/nes-functional/bat.lua').read_text()
    src=src.replace('local history={}', 'local history,masklog={},{}')
    src=src.replace(' frame=frame+1', ' masklog[#masklog+1]=string.char(mask);frame=frame+1')
    src=src.replace('"FMELOG",table.concat(history)', '"FMELOG",table.concat(history),"MASKLOG",table.concat(masklog)')
    script.write_text(src)
    previous=ref.ROOT
    try:
        ref.ROOT=path
        ref.run_script('bat',rom('bat'),'bat',path,disable_db=True,FRAME=FRAME,BASE=FRAME)
    finally:ref.ROOT=previous
    # iNES defaults to 8 KiB WRAM, while the database specifies none.
    # Require the added region to be entirely zero and the rest byte-identical.
    masks=verify_control()
    print('PASS database off',sorted(set(masks)))

def verify_control():
    default=(OUT/'bat.trace').read_bytes()
    data,masks=(OUT/'header-only/bat.trace').read_bytes().rsplit(b'MASKLOG',1)
    offset=len(default)-len(default.split(b'\n',2)[2])+4384
    assert default[offset:].startswith(b'\x89PNG')
    assert data==default[:offset]+bytes(8192)+default[offset:]
    assert len(masks)==FRAME and {v for v in masks if v&24}=={0x1a,0x1e}
    return masks

if __name__=='__main__':
    if sys.argv[1:]==['control']:header_control()
    else:
        capture(int(sys.argv[1]) if len(sys.argv)>1 else FRAME)
        if len(sys.argv)==1:header_control()
