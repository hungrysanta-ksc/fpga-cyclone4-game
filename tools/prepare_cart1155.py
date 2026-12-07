"""Drain outstanding reads and suspend new reads while applying checkpoint words."""
from prepare_cart1154 import OUT as PRIOR,CARTS,GAMES,rom,ROOT,copytree,edit
OUT=PRIOR.with_name('nes-cart1155')
BOARD=OUT/'m5z'
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    copytree(PRIOR/'m5z',BOARD,dirs_exist_ok=True)
    edit(BOARD/'nes_live_joint.sv',('.rom_ready(rom_ready),.rom_request(rom_request)',
        '// Intermediate CPU/PPU addresses are not game reads during state transfer.\n .rom_ready(rom_ready && !state_sleep),.rom_request(rom_request)'))

    # Predecode the last epoch one accepted BEGIN before exhaustion.
    # Keep the wide terminal comparison off the serial counter's enable.
    edit(BOARD/'nes_source_epoch207.sv',
         ('reg exhausted;', 'reg exhausted,at_limit;'),
         ('serial<=0;exhausted<=0;', 'serial<=0;exhausted<=0;at_limit<=0;'),
         ("if(serial==32'hffffffff)exhausted<=1;", "if(at_limit)exhausted<=1;"),
         ('else begin serial<=next_serial;end', "else begin serial<=next_serial;at_limit<=serial==32'hfffffffe;end"))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    for f in (link/'src').glob('nes_*.c'):
        f.write_bytes(f.read_bytes().replace(b'debug1154',b'debug1155').replace(b'DEBUG1154',b'DEBUG1155').replace(b'edition=1154',b'edition=1155'))
        f.touch()

    if mode=='debug':
        # Record the last RUN before a slot restart can reset the per-run counters.
        # No SPI polls or SD writes in the display loop.
        edit(link/'src/nes_runtime_board165.inc',(" nes_cost471_end();",""" nes_cost471_end();
 if(nes_board_id==0xb7){
  uint32_t *buf=(uint32_t *)(void *)log900p;
  _Static_assert(sizeof nes_cost471_phases==72 && sizeof nes_cost471_ops==288 &&
                 sizeof nes_cost474_waits==72 && sizeof nes_budget210.bins==1104,"profile layout");
  buf[0]=0x3531425a;buf[1]=1155;buf[2]=native_runtime165.frames;
  buf[3]=nes_budget210.last_display;buf[4]=nes_cost471_available;
  buf[5]=nes_budget210.failed_transfers;buf[6]=nes_budget210.open;
  buf[7]=native_runtime165.generation;
  memcpy(buf+8,nes_cost471_phases,72);
  memcpy(buf+26,nes_cost471_ops,288);
  memcpy(buf+98,nes_cost474_waits,72);
  memcpy(buf+116,nes_budget210.bins,1104);
 }"""))

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
