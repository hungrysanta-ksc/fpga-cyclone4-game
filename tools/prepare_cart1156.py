"""Allow the synchronous MMC5 metadata port to settle after a CPU ExRAM write."""
from prepare_cart1155 import OUT as PRIOR,CARTS,GAMES,rom,ROOT,copytree,edit
OUT=PRIOR.with_name('nes-cart1156')
BOARD=OUT/'m5z'
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def board():
    copytree(PRIOR/'m5z',BOARD,dirs_exist_ok=True)
    edit(BOARD/'rtl/nes.v',
         ('wire wait_eligible=', '''// On div10 a CPU ExRAM store can change today's BG bank. Mixed-port
// read during write can still return the old metadata on div11. Let
// one uncontended read retire before using a CHR cache hit to advance.
reg exram_turn;
always @(posedge clk) exram_turn <= cart_ce && prg_write && prg_addr[15:10]==6'h17;
wire wait_eligible='''),
         ('(!wait_eligible || cart_ppu_ready)', '(!wait_eligible || (cart_ppu_ready && !exram_turn))'))

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    for f in (link/'src').glob('nes_*.c'):
        f.write_bytes(f.read_bytes().replace(b'debug1155',b'debug1156').replace(b'DEBUG1155',b'DEBUG1156').replace(b'edition=1155',b'edition=1156'))
        f.touch()

    if mode=='debug':
        edit(link/'src/nes_runtime_board165.inc',('buf[1]=1155;', 'buf[1]=1156;'))
if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
