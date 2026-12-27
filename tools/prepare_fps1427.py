# SPDX-License-Identifier: MIT
"""Port the verified NTSC nametable grants and fast ARM endpoint to CS1."""
from pathlib import Path
import shutil
import sys

from arm_cart1426 import ARM as BASE
from prepare_boards1311 import PROBES, REPO, edit

OUT = PROBES/'nes-window1427'
OLD = PROBES/'nes-window1424/bubble/primary'
FIRST = OUT/'active'
NEW = OUT/'sync'
TREE = 'cs1'
IMAGE = 'nes-cs1.bi3'
IDS = (0x81,0x94,0x9b,0xae,0xaf)


def nametable_grants(board):
    # Only adapters with CPU RAM at $380000, separate CIRAM and a
    # seven-clock physical read bound may opt in. Check the port contract.
    assert "{14'h700,prg_ain[10:0]}" in (board/'cart_nrom.sv').read_text()
    arb = board/'nes_native_arbiter165.sv'
    for signal in ('slot && core_safe && !core_request && mem_ready',
                   'if(!mem_response && age>=6)fault<=1;'):
        assert signal in arb.read_text()
    rtl = board/'rtl/nes.v'
    assert '!dma_aout_enable && !apu_dma_request' in rtl.read_text()
    edit(rtl, ('// Qualified only for this fixed NTSC/MMC3 wrapper. No CPU/PPU CE is changed.',
               '// On nametable dots the PPU uses CIRAM. Keep all independent reader gates.'),
         ('assign native_fill_slot=div_cpu==3 && scanline_ppu>=242 && scanline_ppu<260 &&',
          """wire nt_room1427 = scanline_ppu<240 && !ppu_cycle[8] &&
                   (ppu_cycle[2:0]==1 || ppu_cycle[2:0]==2);
assign native_fill_slot=(div_cpu==3 || div_cpu==7) &&
 (nt_room1427 || (scanline_ppu>=242 && scanline_ppu<260)) &&"""),
         (' cpu_rnw && cpu_addr[15];', ' cpu_rnw && (cpu_addr[15] || cpu_addr[15:13]==0);'))
    edit(board/'nes_rom_service.sv',
         ('&&!prefetch_need&&cpu_valid&&cpu_address_valid;',
          "&&!prefetch_need&&((cpu_valid&&cpu_address_valid) || cpumem_addr[21:18]==4'he);"))
    edit(arb, ('NTSC/MMC3 vblank CPU-cache-hit slot',
               'NTSC nametable or vblank slot with CPU hit or internal RAM'))


def board():
    dst = FIRST/TREE
    shutil.copytree(OLD/'fit/inputs', dst)
    nametable_grants(dst)


def monitor():
    # Reuse the two-stage diagnostic monitor. The physical OE path stays intact.
    from unittest.mock import patch
    import prepare_fps1416 as prior
    with patch.multiple(prior,TREE=TREE,RTL=FIRST,DIAG=OUT/'monitor',FINAL=NEW):
        prior.final()
        prior.sync(NEW)
    edit(NEW/TREE/'fitter-guidance.sdc',('|drive_sync[0]','|disable_sync[0]'))


TIGHT = OUT/'bounded'
FINAL = OUT/'ready'


def bounded():
    # CS1 has only board.sdc in its QSF. The archival fitter-guidance file
    # isn't sourced. Apply its original tighter budget to this one failing
    # memory-to-host path. No false path, period or clock phase change.
    dst = TIGHT/TREE
    shutil.copytree(FIRST/TREE,dst)
    guidance=(dst/'fitter-guidance.sdc').read_bytes().splitlines()[-1]
    assert guidance.startswith(b'set_max_delay 5.35 ') and b'check_failed' in guidance
    assert guidance.endswith(b'|drive_sync[0]}]')
    with (dst/'board.sdc').open('ab') as stream:
        stream.write(b'\n# 1427 measured memory-to-host monitor budget\n'+guidance+b'\n')


def ready():
    # As for RUN, asynchronous reset enters IDLE and both release edges
    # keep IDLE. READY therefore already excludes active_reset. Keep the
    # sticky fault and the independent asynchronous physical reader reset.
    dst = FINAL/TREE
    shutil.copytree(NEW/TREE,dst)
    loader = dst/'nes_rom_loader.sv'
    src = loader.read_text()
    assert "if(reset)phase<=16'b1;" in src and "else if(active_reset)phase<=16'b1;" in src
    assert "assign run_enable=!fault && phase[RUN];" in src
    edit(loader, ('assign check_loaded=!active_reset && !fault && phase[READY];',
                  '// READY implies released, exactly like RUN above.\n assign check_loaded=!fault && phase[READY];'))


def arm(trial):
    assert trial in ('fast','scroll')
    for mode in ('debug','release'):
        dst = OUT/trial/mode/'link'
        shutil.copytree(BASE/mode/'link', dst)
        src = dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_budget210.c',1),('nes_checkpoint112.c',2)]:
                edit(src/name,('1426','1427',n))
        edit(src/'nes_native165_bulk.inc',
             ('The AXD, M4B, MXR and NROM', 'The CS1, AXD, M4B, MXR and NROM'),
             ('bool host=(nes_board_id==0x82', 'bool host=((unsigned)(nes_board_id-0x81)<2u'),
             ('nes_board_id==0xad || nes_board_id==0xb0', '(unsigned)(nes_board_id-0xad)<4u'),
             ('nes_board_id==0x95 ||', '(unsigned)(nes_board_id-0x94)<2u || nes_board_id==0x9b ||'))
        if trial=='scroll':
            edit(src/'nes_planner211.c',
                 ('if(nes_board_id==0xa7 && !s->counts[3]',
                  'if((nes_board_id==0xa7 || nes_board_id==0x81) && !s->counts[3]'))
        for c in src.glob('nes_*.c'):
            c.touch()


if __name__=='__main__':
    for option in sys.argv[1:]:
        if option=='board':
            board()
        elif option=='ready':
            ready()
        elif option=='bounded':
            bounded()
        elif option=='monitor':
            monitor()
        else:
            arm(option)
