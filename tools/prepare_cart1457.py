# SPDX-License-Identifier: MIT
"""MXR checkpoint protection. Keep the ROM service response path alive."""
from shutil import copytree
from zipfile import ZipFile
from prepare_boards1311 import edit,REPO
from prepare_cart1456 import ARM as BASE, OUT as PRIOR, MODES
from package_boards1311 import decode,sha
import sys

OUT=PRIOR.parent/'nes-window1457'
OLD=PRIOR.parent/'nes-window1413/mxr05'
BOARD=OUT/'mxr'
ARM=OUT/'candidate'


def board():
    source=OLD/'fit/inputs'
    previous=(OLD/'nes-mxr.bi3').read_bytes()
    assert decode(previous)==(OLD/'fit/board.rbf').read_bytes()
    for mode in MODES:
        with ZipFile(PRIOR/'handoff'/f'NES-1456-{mode.upper()}-SD-ROOT.zip') as z:
            assert z.read('sd2snes/nes-mxr.bi3')==previous
    copytree(source,BOARD,dirs_exist_ok=True)
    edit(BOARD/'nes_live_joint.sv',
         ('.rom_ready(rom_ready),.rom_request(rom_request)',
          '// The CPU and mapper are only partially restored while the walker sleeps.\n'
          ' .rom_ready(rom_ready && !state_sleep),.rom_request(rom_request)'))
    assert 'rom_request=!reset && !fault && rom_ready &&' in (BOARD/'nes_rom_service.sv').read_text()
    print('MXR previous',sha(previous),flush=True)


def debug():
    # Release is the identical 1456 binary. Record the last checkpoint exchange
    # in debug only, without another SPI command or an SD write during play.
    for mode in MODES:
        copytree(BASE/mode/'link',ARM/mode/'link',dirs_exist_ok=True)
    src=ARM/'debug/link/src'
    for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
        edit(src/name,('1456','1457',n))
    edit(src/'nes_checkpoint_host.c',
         ('static bool command(', 'unsigned qs1457;\nstatic bool command('),
         ('    if(!exchange(tx,rx)) return false;', """    qs1457=(qs1457&0xffff0000u)|((unsigned)(op|0x40)<<8);
    if(!exchange(tx,rx)) return false;"""),
         ('    return nes_wire_crc807(rx,12)==rx[12] && !(rx[1]&FAULT);',
          """    bool valid=nes_wire_crc807(rx,12)==rx[12];
    qs1457=(qs1457&0xffff0000u)|((unsigned)(valid?op:op|0x80)<<8)|rx[1];
    return valid && !(rx[1]&FAULT);"""),
         ('    if(!wait_flags(t->exchange,PENDING|BUSY|SAFE|READING,',
          """    qs1457=index<<16;
    if(!wait_flags(t->exchange,PENDING|BUSY|SAFE|READING,"""))
    edit(src/'nes_checkpoint_gpio.inc',('    const unsigned slot=ff3_next_slot;',
         '    extern unsigned qs1457;qs1457=0xffff0000u;\n    const unsigned slot=ff3_next_slot;'))
    edit(src/'nes_menu_diagnostic.c',
         (' char text[320];\n int n=snprintf(text,sizeof text,',
          ' extern unsigned qs1457;\n char text[320];\n int n=snprintf(text,sizeof text,'),
         (' if(n<=0 || (unsigned)n>=sizeof text)return;',
          """ if(n<=0 || (unsigned)n>=sizeof text)return;
 if(nes_run136.first_error==11 && (unsigned)n+13<sizeof text){
  int len=snprintf(text+n-1,sizeof text-n+1," qs=%08lx\\n",(unsigned long)qs1457);
  if(len!=13)return;
  n+=len-1;
 }"""))
    for path in src.glob('nes_*.c'):path.touch()


def image():
    import image_cart1413 as validator
    old=OLD/'fit/inputs'
    def hashes(tree):
        return {x.relative_to(tree).as_posix():sha(x.read_bytes()) for x in tree.rglob('*') if x.is_file()}
    prior=hashes(old)
    now=hashes(BOARD)
    assert now.keys()==prior.keys()
    assert [p for p in now if prior[p]!=now[p]]==['nes_live_joint.sv']
    stats=validator.validate_image('mxr',OUT,ARM)
    assert stats['STA_checks']==57 and stats['min_slack_ns']>=0


if __name__=='__main__':
    for action in sys.argv[1:] or ['board','debug']:
        {'board':board,'debug':debug,'image':image}[action]()
