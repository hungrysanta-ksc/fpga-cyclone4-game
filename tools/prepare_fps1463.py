# SPDX-License-Identifier: MIT
"""1463: only the shipping host-clock SPI paths; optional mapper 191 long trace."""
import re,sys
from shutil import copytree
from prepare_boards1311 import edit
from spi_fps1463 import BASE,OUT,boards

def routes(src):
    text=(src/'nes_menu_diagnostic.c').read_text()
    paths=re.search(r'boards\[\]="(.*?)"',text)[1].replace('\\000','\0')
    offsets=list(map(int,re.search(r'path_offset\[78\]=\{(.*?)\}',text)[1].split(',')))
    assert len(offsets)==78 and 'unsigned index=id-0x7c;' in text
    names={i+124:paths[n:].split('\0')[0] for i,n in enumerate(offsets)}
    active=set(boards())-{'chrram-debug'}
    assert set(names.values())-active=={'unv','uorom'} and active<=set(names.values())
    assert {n for n,k in names.items() if k not in active}=={0x9a,0xa5}
    return {n:k for n,k in names.items() if k in active}

def prepare(trial,mode):
    assert trial in ('trial','long','control') and (mode=='debug' or trial=='trial')
    link=OUT/trial/mode/'link'
    copytree(BASE/'trial'/mode/'link',link)
    src=link/'src'
    routes(src)
    bulk=src/'nes_native165_bulk.inc'
    text=bulk.read_text()
    control=' && nes_board_id!=0x87' if trial=='control' else ''
    edit(bulk,(text[text.index(' /* The MS, JBR,'):text.index(' && ((op-0xd0u)')],''' /* 1463: only IDs routed to the 42 qualified PLL endpoints.
  * The two unused legacy offsets, diagnostics and unknown IDs stay at /32. */
 extern uint8_t nes_board_id;
 unsigned op=tx[0];
 bool host=((unsigned)(nes_board_id-0x7c)<78u && nes_board_id!=0x9a && nes_board_id!=0xa5'''+control+')'))
    if mode=='debug':
        for name,count in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/name,('1462','1463',count))
    if trial!='trial':
        # No extra SPI transfers; keep the sticky first failure, bounded poll
        # loops and clock guard. Persist only after restoring the SD menu.
        edit(src/'nes_runtime_board165.inc',
             ('NULL,6000,&work.resident,','NULL,nes_board_id==0x87?0u:6000u,&work.resident,'))
        edit(src/'nes_native_runtime165.c',
             ('static bool fail(','''uint32_t last_wire1463,elapsed1463;
static bool fail('''),
             ('if((uint32_t)(s->ticks(s->ctx)-s->started)>=s->limit)',
              'if(s->limit && (uint32_t)(s->ticks(s->ctx)-s->started)>=s->limit)'),
             ('||!limit||limit>=0x80000000u','||(!limit && nes_board_id!=0x87)||limit>=0x80000000u'),
             ('s->started=ticks(ctx);','last_wire1463=elapsed1463=0;s->started=ticks(ctx);'),
             ('s->inside_transfer=false;', '''last_wire1463=(opcode<<24)|((unsigned)ok<<23)|n;
 s->inside_transfer=false;'''),
             (' if(s->steps++==4194304u)', ''' static uint32_t watchdog_tick1463;
 uint32_t now1463=s->ticks(s->ctx);
 elapsed1463=now1463-s->started;
 if(now1463!=watchdog_tick1463){watchdog_tick1463=now1463;s->steps=0;}
 if(s->steps++==4194304u)'''))
        edit(src/'nes_menu_diagnostic.c',
             (' char text[320];',' extern uint32_t last_wire1463,elapsed1463;\n char text[392];'),
             (r'long=%u\n",',r'long=%u wire=%08lx ticks=%lu m191='+
              ('2625' if trial=='control' else '5250')+r'\n",'),
             ('!native_runtime165.limit);','!native_runtime165.limit,(unsigned long)last_wire1463,(unsigned long)elapsed1463);'))
    for p in src.glob('nes_*.c'):p.touch()

if __name__=='__main__':
    for name in sys.argv[1:]:
        if name=='trial':prepare(name,'release')
        prepare(name,'debug')
