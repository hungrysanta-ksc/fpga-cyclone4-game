# SPDX-License-Identifier: MIT
"""Mesen NMI -> AXD BF9093 or VRC3, then native SAVE, STOP and cold LOAD."""
from pathlib import Path
import shutil
import struct
import sys
from unittest.mock import patch

import loader_cart1102 as spi
from play_cart1424 import rom
from test_cart1102 import run, seed
from test_boards1311 import change
from v73_cart1424 import AXD, OUT, TRIAL

VRC = OUT/TRIAL/'v73'


def image(game, key, root):
    capture = OUT/'ref'/key
    raw = (capture/'state').read_bytes()
    frame = int(raw.split(b' ',1)[0])
    # Exclude the separate MMC5 ExRAM fixture from these two snapshots.
    (root/(key+'.trace')).write_bytes(raw[:-1024]+b'\x89PNG')
    state = seed(key,OUT=root)
    state[20] &= ~8
    writes = list(struct.iter_unpack('<HHB',(capture/'events').read_bytes()))
    assert writes and all(f<=frame for f,_,_ in writes)
    if game=='dizzy':
        # BF9093 (no bus conflicts), not the Fire Hawk single-screen latch.
        assert not any(a==0x9000 or 0x6000<=a<0x8000 for _,a,_ in writes)
        word = [v for _,a,v in writes if a>=0x8000][-1]&15
    else:
        assert game=='sala'
        page = reload = enabled = after_ack = small = 0
        for _,addr,value in writes:
            reg = addr>>12
            if 8<=reg<=11:
                shift = (reg-8)*4
                reload = (reload & ~(15<<shift)) | ((value&15)<<shift)
            elif reg==12:
                after_ack,enabled,small = value&1,value>>1&1,value>>2&1
            elif reg==13:
                enabled = after_ack
            elif reg==15:
                page = value&7
        # Mesen write history has no counter phase. This scene is after ACK
        # with the IRQ disabled and the next NMI reloads the entire timer.
        assert reload==0x9f00 and not enabled and not after_ack and not small
        assert any(0x6000<=a<0x8000 for _,a,_ in writes)
        word = reload | reload<<16 | page<<32
    struct.pack_into('<QQ',state,264,word,0)
    assert len(state)==21264
    return state


def play(game, stamp, root):
    key = game+stamp
    root.mkdir(parents=True,exist_ok=True)
    state = image(game,key,root)
    # The existing bench uses these two internal tree names to select its
    # 8 KiB M9K CHR RAM model. Each is a fresh copy of the indicated RTL.
    if game=='dizzy':
        tree,src,chip,width = 'axd',AXD,0xa4,18
    else:
        tree,src,chip,width = 'axu',VRC,0xc4,17
    shutil.copytree(src,root/tree)
    def adapt(tb):
        if game=='dizzy':
            tb = change(tb,'nes_rom_early service(',"nes_rom_early service(.ax_small(1'b0),")
            tb = change(tb,'nes_probe core(',"nes_probe core(.ax_small(1'b0),.ux_config(4'd15),")
            visible = 'core.core.multi_mapper.page'
        else:
            visible = 'core.core.multi_mapper.image'
            tb = change(tb,'reg tracking=0;', """reg tracking=0;
 integer splits=0;
 always @(posedge clk) if(tracking && core.core.cart_ce && core.core.prg_write &&
   core.core.prg_addr[15:12]==4'hd && core.core.mapper_irq) splits++;
 """)
            tb = change(tb,'if(cpu_reads<64', '''if(splits<2)$fatal(1,"missing VRC3 split IRQ");
 $display("VRC3 split acknowledgements=%0d",splits);
 if(cpu_reads<64''')
        for check in ('if(loads!=WORDS)','if(saves!=WORDS'):
            tb = change(tb,check,f'''if({visible}!==checkpoint[33])
    $fatal(1,"mapper state %h expected %h",{visible},checkpoint[33]);
  '''+check)
        return tb
    run(key,OUT=root,GAMES={key:(tree,0)},CARTS={tree:(chip,width,13,0)},
        seed=lambda _:state,rom=lambda _:rom(game),adapt=adapt,buttons=0)


def boot():
    """Use the AXD dual-clock loader, retained STOP and display-lease checks."""
    import test_boards1344 as base
    simulate = spi.run
    for board, chip, width, arg in ((AXD,0xa4,18,30),(VRC,0xc4,17,2)):
        def fixture(name,_board,top,tb,files,**kwargs):
            tb = change(tb,"packet('h60,0,2)",f"packet('h60,0,{arg})")
            tb = change(tb,"packet('h60,0,2+fast)",f"packet('h60,0,{arg}+fast)")
            if board==VRC:
                tb = change(tb,".ux_config(ux_config),.ax_small(ax_small),","")
                tb = change(tb,"if(rx[1]!=='hd2)", "if(rx[1]!==PROFILE)")
                tb = change(tb," || ax_small!==0", "")
                tb = change(tb,'if(ax_small!==0)$fatal(1,"geometry");',
                            'if(top.ux_total!==N)$fatal(1,"geometry");')
                tb = change(tb,"packet('h60,0,130)", "packet('h60,0,2)")
            else:
                tb = change(tb,"if(ax_small!==0)", "if(ax_small!==0 || ux_config!==15 || top.ux_total!==N)")
            return simulate('boot-'+board.name,board,top,tb,files,OUT=VRC.parent)
        with patch.dict(base.CARTS,{'unh':(chip,width,13,0)}),patch.object(spi,'run',fixture):
            base.boot(VRC.parent,'unh')


def replay(case):
    if case=='cv-irq':
        return spi.run('irq', VRC, 'v73unit_cart1424',
                       Path(__file__).with_name('v73unit_cart1424.sv').read_text(),
                       'cart_nrom',OUT=VRC.parent)
    if case=='cv-boot':
        return boot()
    game,stamp,folder = case.split(':')
    assert game in ('sala','dizzy') and stamp.isdigit() and folder.isalnum()
    return play(game,stamp,OUT/folder)


if __name__=='__main__':
    for case in sys.argv[1:]:
        replay(case)
        print('PASS',case,flush=True)
