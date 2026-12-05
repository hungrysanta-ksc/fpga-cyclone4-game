"""Capture Bokosuka Wars gameplay at consecutive NMIs."""
from prepare_cart1125 import *
import probe_surom1085 as ref

FRAME=750
def capture(frame=FRAME):
    lua=(ROOT/'tests/nes-functional/fme1103.lua').read_text()
    lua=lua[:lua.index('emu.addMemoryCallback(function(a,v)\n if a<')]+'''low[0]=true
emu.addEventCallback(function()
 emu.setInput({start=frame>60 and frame<220 and frame%101<5,right=frame>240 and frame<@BASE@},0)
'''+lua[lua.index('end,emu.eventType.inputPolled)'):]
    lua=lua.replace('if n>=8192 then dump(m.nesWorkRam,8192) end','')
    previous=ref.ROOT
    try:
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            script=path/'tests/nes-functional/boko.lua'
            script.parent.mkdir(parents=True,exist_ok=True)
            script.write_text(lua)
            ref.ROOT=path
            data=ref.run_script('boko',rom('boko'),'boko',path,FRAME=n,BASE=frame)
            sig=b'\x89PNG\r\n\x1a\n'
            head,*shots=data.split(sig)
            print(head.split(b'\n',2)[:2],len(head.split(b'\n',2)[-1]),len(shots))
            assert shots and not head.startswith(b'NO_MATCH')
            for i,s in enumerate(shots):(path/('boko'+(str(i) if i else '')+'.png')).write_bytes(sig+s)
    finally:ref.ROOT=previous

if __name__=='__main__':capture()
