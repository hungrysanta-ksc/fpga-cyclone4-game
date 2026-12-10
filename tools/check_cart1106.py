"""Recheck both firmware links, four left-edge combinations and the final overlay."""
import json,sys
from pathlib import Path
from prepare_cart1106 import OUT,PRIOR,CARTS,ALL,ARGS,TB,GAMES,rom
from check_cart1105 import checks,menu,audit
from test_clip1070 import run
from test_menu1092 import overlay,run_case,MESEN
from tempfile import TemporaryDirectory

def raw_mode_menu():
    # Start the dialog with the mode used by a composed raw row still latched.
    # Redirect only the opening blank call to a fixture in unused test ROM.
    result={}
    with TemporaryDirectory(prefix='raw-menu-') as temp:
        work=Path(temp)
        for version,src in ((1105,PRIOR),(1106,OUT)):
            rom=bytearray((OUT.parent/'nes-ff3-1050/client/sink165.sfc').read_bytes())
            program=bytes.fromhex((src/'m4sc/sink-program.hex').read_text())
            code,labels=overlay(turbo=True,shoulders=True,settle=version==1106)
            assert program[0x1400:0x1400+len(code)]==code
            rom[:len(program)]=program
            call=b'\x20'+labels['blank'].to_bytes(2,'little')
            at=rom.index(call,labels['open']-0x8000,labels['open']-0x8000+24)
            rom[at:at+3]=bytes.fromhex('20 00 b0')
            rom[0x3000:0x3009]=call+bytes.fromhex('a9 03 8d 05 21 60')
            (work/'sink165.sfc').write_bytes(rom)
            (work/'menu-labels.json').write_text(json.dumps(labels))
            try:
                run_case(work,MESEN,'resume',shoulders=True)
            except RuntimeError as err:
                if version!=1105 or 'rendered title pixels missing' not in str(err):raise
                result[version]='input works, rendered title pixels missing'
            else:
                result[version]='title, commands, B resume, VRAM and CGRAM restored'
    print(result)
    (OUT/'raw-menu.json').write_text(json.dumps(result))

def display():
    menu(OUT,CARTS,settle=True)
    raw_mode_menu()
    client=OUT/'client'
    client.mkdir(exist_ok=True)
    base=OUT.parent/'nes-compat1070/client'
    game=bytearray((base/'sink165.sfc').read_bytes())
    program=bytes.fromhex((OUT/'m4lc/sink-program.hex').read_text())
    assert game[:0x13c0]==program[:0x13c0] and game[0x1a40:0x1c00]==program[0x1a40:]
    assert program[0x13c0:0x1400]==game[0x7fc0:0x8000]
    game[:len(program)]=program
    (client/'sink165.sfc').write_bytes(game)
    (client/'body.bin').write_bytes((base/'body.bin').read_bytes())
    rows=run(OUT)
    (OUT/'clip.json').write_text(json.dumps(rows))

if __name__=='__main__':
    if 'menu' in sys.argv:display()
    elif 'audit' in sys.argv:
        for name in ('nes2','test'):
            audit(Path.home()/'Downloads'/name,OUT=OUT,PRIOR=PRIOR,count=29)
    else:checks(OUT=OUT,CARTS=ALL,GAMES=GAMES,rom=rom)
