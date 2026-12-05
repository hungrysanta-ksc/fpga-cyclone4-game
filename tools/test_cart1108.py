"""Compare identical StarTropics PPU samples across the two HKROM boards."""
import sys
import tempfile
from pathlib import Path
import loader_cart1102 as spi
from prepare_cart1108 import OUT,PRIOR,CARTS,GAMES,ARGS,rom
from test_cart1102 import seed
from test_cart1105 import test
from test_cart1107 import registers

def reference(npc=False):
    from check_cart1108 import physical
    from play_cart1102 import capture
    import probe_surom1085 as runner
    s=(spi.TESTS/'play1102.lua').read_text().replace('if @HKROM@ then\n  local function press',
        'if @HKROM@ then\n  if frame>=2300 then emu.setInput({select=frame>=2310 and frame<2314},0);return end\n  local function press')
    s=s.replace('frame%150==0','frame>=2308 and (frame<2330 or frame%10==0)')
    target=OUT
    if npc:
        # Walk from the same slot to the villager at the entrance of Coralcola.
        target=OUT/'npc'
        target.mkdir(exist_ok=True)
        s=s.replace('select=frame>=2310 and frame<2314','''
          down=frame>=2310 and frame<2340 or frame>=3530 and frame<3700 or frame>=3760 and frame<3840,
          left=frame>=2340 and frame<2510 or frame>=2650 and frame<2900 or frame>=3420 and frame<3530
             or frame>=3700 and frame<3760 or frame>=3840 and frame<3952,
          up=frame>=2510 and frame<2650 or frame>=2900 and frame<2970 or frame>=3015 and frame<3065
             or frame>=3100 and frame<3420 or frame>=3952 and frame<4005,
          right=frame>=2970 and frame<3015 or frame>=3065 and frame<3100,
          a=frame>=4005 and frame<4010''')
        s=s.replace('frame>=2308 and (frame<2330 or frame%10==0)','frame>=2300 and (frame-2300)%20==0')
    source='local src="'+''.join('\\%03d'%b for b in physical())+'"\n'
    s=s.replace('local function dump',source+(spi.TESTS/'star1108.lua').read_text()+'\nlocal function dump')
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/'tests/nes-functional'
        p.mkdir(parents=True)
        (p/'play1102.lua').write_text(s)
        old=runner.ROOT
        try:
            runner.ROOT=Path(temp)
            capture('star',4160 if npc else 2390,OUT=target,rom=rom)
        finally:
            runner.ROOT=old

def scene(key):
    # Hook at the first PHA in the NMI handler. NMI_n_o must already be low.
    b=seed('star',OUT=OUT/'npc' if key=='npc' else OUT)
    b[20]&=~8
    return b

def display(npc=False):
    base=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    def run(name,board=OUT,source=OUT,tb=base):
        log=spi.run('replay-'+name,board/'hkrom','replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=source/('npc-pins.txt' if npc else 'star-pins.txt'))
        print(name,[l for l in log.splitlines() if l.startswith(('# PASS','# CAPTURE'))],flush=True)
    if npc:
        from test_cart1102 import run as native
        native('npc',OUT=OUT,GAMES={'npc':GAMES['star']},CARTS=CARTS,seed=scene,
               rom=lambda _:rom('star'),pins_only=True)
        run('1107-npc',board=PRIOR)
        run('1108-npc')
        return
    run('1107-star',board=PRIOR)
    run('1108-star')
    run('1108-field',source=PRIOR)
    run('1108-third',tb=base.replace('ppu_ce=1;tick();',
        'if(scanline>=200 && scanline<210)palette[20]=~palette[20];ppu_ce=1;tick();'))
    run('1108-spot',tb=base.replace('color=rgb;', "color=(y==185 && x==33)?6'h30:rgb;"))

if __name__=='__main__':
    for key in sys.argv[1:] or ['capture','registers','loaders','star','display','npc']:
        if key=='capture':
            reference()
            reference(npc=True)
        elif key=='npc':display(npc=True)
        elif key=='registers':registers(OUT=OUT)
        elif key=='display':display()
        else:test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
