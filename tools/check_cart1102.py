"""Exercise the release path, debug CRC, L+R program and SD state files."""
from prepare_cart1102 import OUT,CARTS
from play_cart1102 import GAMES,rom
from check_surom1085 import Machine,fat16,classify,debug_crc,run
from check_ff12_slot1066 import boot,load
from check_cart_state1059 import state
from package_nes_kirby1027 import digest
from test_menu1092 import overlay,run_case,MESEN
from pathlib import Path
from tempfile import TemporaryDirectory
import json,struct,sys

def profile(key,GAMES=GAMES,CARTS=CARTS):
    n=GAMES[key][0]
    return CARTS[n][0] if n!='su' else 0x8f

def menu_ids(mode,OUT=OUT,end=0x93):
    m=Machine(OUT/mode/'link/src',fat16())
    seen=[]
    for i in range(256):
        m.u.mem_write(m.sym['nes_board_id'],bytes([i]))
        if m.call("nes_checkpoint_available"):seen.append(i)
    assert seen==list(range(0x7c,end))
    return seen

def linked(*,OUT=OUT,GAMES=GAMES,CARTS=CARTS,rom=rom,state_size=21264):
    results={}
    for key,(n,crc) in GAMES.items():
        d=rom(key).read_bytes()
        b=profile(key,GAMES,CARTS)
        a=results[key]={}
        for mode in ('release','debug'):
            m=Machine(OUT/mode/'link/src',fat16())
            expected=0x86 if key in ('dq','cocoron','herc') else b
            if b in (0xa9,0xab) and d[7]==0x10 and len(d)==0x80010:expected=0xaa
            assert classify(m,d[:16],len(d))==expected
            m.u.mem_write(m.sym['nes_board_id'],bytes([b]))
            assert m.call("nes_checkpoint_available")==1
            a[mode]=state(b,crc,len(d)-16,state_size,root=OUT,mode=mode,battery_bytes=128 if b==0xa9 else 256 if b==0xaa else 8192,has_battery=b in (0xa9,0xaa) or bool(d[6]&2))
        assert debug_crc(d,OUT,b)==1
        a['menu']=run(b,OUT,1,raw=d,image='/sd2snes/nes-'+n+'.bi3',
                       slot_replies=[bytes([b,0x82,0])+(len(d)-16).to_bytes(3,'big')])
        if key in ('dq','cocoron','herc'):
            bad=d[:-1]+bytes([d[-1]^1])
            assert debug_crc(bad,OUT,0x86)==0
            run(0x86,OUT,1,raw=bad,image='/sd2snes/nes-sx.bi3',reject_crc=True)
        print(key,a,flush=True)
    (OUT/'arm.json').write_text(json.dumps(results,indent=2))

def reload(key,mode,game,*,OUT=OUT,GAMES=GAMES,CARTS=CARTS,rom=rom):
    disk=fat16()
    path=rom(key)
    def start():
        m=boot(OUT,mode,disk,path.name)
        m.rom(GAMES[key][1])
        m.u.mem_write(m.sym['nes_board_id'],bytes([profile(key,GAMES,CARTS)]))
        if 'nes_cart_battery' in m.sym:
            m.u.mem_write(m.sym['nes_cart_battery'],bytes([2 if key in ('z1','z3') else rom(key).read_bytes()[6]&2]))
        m.u.mem_write(m.sym['nes_cart_bytes'],struct.pack('<I',path.stat().st_size-16))
        m.state=bytearray(len(game))
        m.battery=bytearray(8192)
        return m
    m=start()
    m.flags=0
    m.state[:]=game
    assert m.call('nes_menu_state_io',1,0,live=True)==1 and m.writes
    assert m.call('nes_menu_state_resume')==1
    m=start()
    assert load(m,0) and not m.flags and not m.writes and m.state==game
    return digest(m.state)

def menu(OUT=OUT,CARTS=CARTS,*,settle=False,client_root=None):
    code,labels=overlay(turbo=True,shoulders=True,settle=settle)
    with TemporaryDirectory(prefix='menu1102-') as folder:
        work=Path(folder)
        game=bytearray(((client_root or OUT.parent)/'nes-ff3-1050/client/sink165.sfc').read_bytes())
        programs={bytes.fromhex((OUT/name/'sink-program.hex').read_text()) for name in CARTS}
        assert len(programs)==1
        program=programs.pop()
        assert program[0x1400:0x1400+len(code)]==code
        game[:len(program)]=program
        (work/'sink165.sfc').write_bytes(game)
        (work/'menu-labels.json').write_text(json.dumps(labels))
        for kind in ('resume','load','exit','turbo'):
            (OUT/f'menu-{kind}.log').write_bytes(run_case(work,MESEN,kind,shoulders=True))
            print(kind,flush=True)
if __name__=='__main__':
    menu() if 'menu' in sys.argv else linked()
