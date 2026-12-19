"""MMC3 vertical-start pilot. Use the FLOAT wrapper, one seat."""
import shutil
import sys
from unittest.mock import patch

from prepare_boards1312 import OUT
from test_boards1311 import change, geometry_cases
import play_cart1137 as gun
import play_cart1138 as pair
import test_cart1138 as old
from test_cart1137 import display
from test_cart1142 import reset_guard
from test_cart1102 import run,seed
from loader_cart1102 import loader,checkpoint,run as simulate

CARTS = gun.CARTS | pair.CARTS
GAMES = gun.GAMES | pair.GAMES


def rom(key):
    return (gun if key=='gun' else pair).rom(key)


def scene(key):
    data=seed(key,OUT=OUT/'captures')
    assert data[40]&16
    data[20]&=~8
    return data


def io(root,name,*,guard=None):
    small=int(name=='m4sv')
    bits=CARTS[name][1]
    def transfer(tb):
        tb=reset_guard(tb).replace("count<'h80000",f"count<'h{(1<<bits)+262144:x}")
        if not small:
            tb=change(tb,"edge_write(n-1);","edge_write(prg+'h1ffff);edge_write(prg+'h20000);edge_write(n-1);")
            tb=change(tb,"addr+=n-prg","addr+='h20000")
        tb=geometry_cases(tb,small,prefix='m4',family='bb')
        return guard(tb,small) if guard else tb
    loader('m4v',OUT=root,CARTS={'m4v':CARTS[name]},adapt=transfer)
    for p in root.glob('loader-m4v-*.log'):
        shutil.copyfile(p,root/p.name.replace('m4v',name))

    def regs(n,b,top,tb,units,**kw):
        tb=change(tb,'cart_top dut(',f"cart_top dut(.prg_mask(21'd{(1<<bits)-1}),")
        tb=change(tb,"(1<<18)-1))$fatal(1,\"PRG mask",f"(1<<{bits})-1))$fatal(1,\"PRG mask")
        simulate('registers-'+name,b,top,tb,units,OUT=root)
    with patch.object(old.spi,'run',regs),patch.object(old,'OUT',root),patch.object(old,'CARTS',{'m4v':CARTS[name]}):
        old.registers()


def play(root,key):
    name,crc=GAMES[key]
    small=int(name=='m4sv')
    games={key:('m4v',crc)}
    chips={'m4v':CARTS[name]}
    cfg=f".m4_small(1'b{small}),"
    def adapt(tb):
        tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
        tb=change(tb,'nes_rom_early service(', 'nes_rom_early service('+cfg)
        return change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    run(key,OUT=root,GAMES=games,CARTS=chips,rom=rom,seed=scene,adapt=adapt,record_trace=True)
    checkpoint(OUT=root,CARTS=chips,cart_name='m4v',scene=key)
    for p in root.glob('checkpoint-*.log'):
        shutil.copyfile(p,root/(key+'-'+p.name))
    display(key,OUT=root,GAMES=games,edition=1312)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:] or [*CARTS,*GAMES,'legacy']:
        if key=='legacy':
            # Compare the exact same NMI, not captures from separate boots.
            original=root/'legacy'
            original.mkdir(exist_ok=True)
            shutil.copytree(pair.OUT/'fit-m4lv/inputs',original/'m4lv')
            run('wood',OUT=original,GAMES=pair.GAMES,CARTS=pair.CARTS,rom=rom,seed=scene,
                record_trace=True,adapt=lambda tb:change(tb,'%d %h %h %h %h','%d %b %h %h %h'))
        elif key in CARTS:
            io(root,key)
        else:
            play(root,key)
        print('PASS',key,flush=True)
