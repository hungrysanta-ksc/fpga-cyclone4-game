from prepare_cart1115 import *
from play_cart1102 import capture
import probe_surom1085 as r
def reference(key,frame,path=OUT):
    s=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    if key=='tsubasa':
        s=s.replace('local dq=@SU@','''if frame>=310 then
    emu.setInput({down=frame%140<6 or frame%140>=16 and frame%140<22,
        a=frame%140>=36 and frame%140<42, start=frame%180<5},0)
    return
 end
 local dq=@SU@''')
    if path.name=='following':
        s=s.replace(' local dq=@SU@',f' if frame>={frame-1} then emu.setInput({{up=true}},0);return end\n local dq=@SU@')
        s=s.replace('if frame>=310 then',f'if frame>=310 and frame<{frame-1} then')
    prev=r.ROOT
    try:
        r.ROOT=path
        dest=path/'tests/nes-functional/play1102.lua'
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_text(s)
        capture(key,frame,OUT=path,rom=rom)
    finally:r.ROOT=prev
def initial():
    for key in GAMES:
        data=r.run_script(key+'-init',rom(key),'initial1115',OUT,MMC1=str(key=='tsubasa').lower())
        print(key,data,flush=True)

def following():
    for key,frame in [('ultra',3601),('tsubasa',3301)]:
        reference(key,frame,OUT/'following')

if __name__=='__main__':
    initial()
    following()
    reference('tsubasa',3300)
    reference('ultra',3600)
