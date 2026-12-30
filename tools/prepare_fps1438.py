# SPDX-License-Identifier: MIT
"""Retain checked tiles between external snapshot generations."""
import shutil
from prepare_fps1436 import ARM as BASE, MODES, IDS, edit
from test_fps1438 import OUT, OLD, change

def prepare(src,dst):
    shutil.copytree(src,dst)
    f=dst/'nes_chr_snapshot.sv'
    s=f.read_text()
    s=change(s,' assign clean_pages=0;',""" // Header 2234 uses the low three physical 1 KiB page bits.
 // Fold all higher banks together. Aliases only cause extra uploads.
 // invalid is the physical write strobe (live and checkpoint restore).
 // changed_group comes from the same address on that edge.
 reg [7:0] dirty, captured;
 assign clean_pages=~captured;
 always @(posedge clk) begin
   if(reset || discard) begin
     dirty<=8'hff;
     captured<=8'hff;
   end else if(start && can_start) begin
     captured<=dirty;
     dirty<=0;
   end else if(invalid) begin
     dirty[changed_group[5:3]]<=1;
   end
 end""")
    if dst.name=='m5d':
        # This board caches one selected 8 KiB window. A bank switch
        # invalidates the whole view, including writes while unmapped.
        assert 'assign invalid=update || switch_bank;' in (src/'nes_checkpoint_memory.sv').read_text()
        s=s[:s.index(' // Header 2234')]+""" // Cache only across an unchanged mapped window.
 reg dirty, captured;
 assign clean_pages={8{!captured}};
 always @(posedge clk) begin
   if(reset || discard) begin dirty<=1; captured<=1; end
   else if(start && can_start) begin captured<=dirty; dirty<=0; end
   else if(invalid) dirty<=1;
 end
"""+s[s.index(' assign frame_unchanged=0;'):]
        f.write_text(s)
        return
    assert 'stable=valid && !changed' in (src/'nes_checkpoint_memory.sv').read_text()
    assert 'assign invalid=changed;' in (src/'nes_checkpoint_memory.sv').read_text()
    f.write_text(s)

ARM=OUT/'trial'
PRIOR=OUT.parent/'nes-window1437'


def firmware():
    for mode in MODES:
        dst=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1436','1438',n))
        for f in src.glob('nes_*.c'):
            f.touch()


SOURCES={'fk':'nes-window1409/fk02/fit','n19r':'nes-window1413/n19e/fit',
         'm5j':'nes-window1410/m5j01/fit','m5w':'nes-window1352/trial03/fit',
         'm5d':'nes-cart1153/fit-m5d'}

def extend():
    from zipfile import ZipFile
    from package_boards1311 import decode
    for tree,name in SOURCES.items():
        fit=OUT.parent/name
        dst=OUT/tree/tree
        route=tree in ('fk','n19r')
        with ZipFile(PRIOR/'handoff'/'NES-1437-RELEASE-SD-ROOT.zip') as archive:
            assert decode(archive.read('sd2snes/nes-'+tree+'.bi3'))==(
                (BASE.parent/tree/'route' if route else fit)/'board.rbf').read_bytes()
        prepare(fit/'inputs',dst)
        if route:
            shutil.copyfile(BASE.parent/tree/'client/sink-program.hex',dst/'sink-program.hex')


if __name__=='__main__':
    firmware()
    extend()
    prepare(OLD/'cool02/cool', OUT/'trial/cool')
