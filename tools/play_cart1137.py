"""Sample the Gun-Nac shop, transition and active scroll at consecutive NMIs."""
from prepare_cart1115 import ROOT,OUT as BASE,Path,copytree,crc32
from play_cart1102 import capture
import probe_surom1085 as ref
import sys
OUT=BASE.with_name('nes-cart1137')
PRIOR=BASE.with_name('nes-cart1136')
CARTS={'m4sv':(0x97,17,18,1)}
GAMES={'gun':('m4sv',0x2785857f)}
def rom(key):
    return next(p for p in (Path.home()/'Downloads/fixed1').glob('*.nes') if crc32(p.read_bytes())==0x2785857f)
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def play(key,frame):
    text=(ROOT/'tests/nes-functional/play1102.lua').read_text()
    text=text[:text.index(' local dq=')]+f""" if frame>={frame} then emu.setInput({{up=true}},0);return end
 emu.setInput({{start=frame>600 and frame<1080 and frame%161<5,a=frame>700 and frame%67<5}},0)
"""+text[text.index('end,emu.eventType.inputPolled)'):]
    for i,path in enumerate((OUT,OUT/'following')):
        ref.ROOT=path
        file=path/'tests/nes-functional/play1102.lua'
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_text(text)
        capture(key,frame+i,OUT=path,rom=rom,disable_db=True)
if __name__=='__main__':
    for arg in sys.argv[1:]:
        k,n=arg.split('=')
        play(k,int(n))
