"""Consume a standard trainer only with a verified flat 8 KiB CPU RAM window."""
from prepare_cart1120 import ROOT,OUT as PRIOR,copytree,edit,Path,rom,CARTS,GAMES
OUT=PRIOR.with_name('nes-cart1121')
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=src/name
        f.write_bytes(f.read_bytes().replace(b'debug1120',b'debug1121').replace(b'DEBUG1120',b'DEBUG1121').replace(b'edition=1120',b'edition=1121'))
    edit(src/'nes_menu_diagnostic.c',
        ('uint8_t nes_board_id,nes_cart_battery;', 'uint8_t nes_board_id,nes_cart_battery,nes_trainer;'),
        (' return nes_cart_profile(&c);',''' if(!(c.wiring&4))return nes_cart_profile(&c);
 // Only an unbanked work/save RAM window can receive the trainer.
 if(c.format==NES_20 && c.work_ram!=7 && c.work_ram!=0x70)return 0;
 c.wiring &= ~4u;
 unsigned id=nes_cart_profile(&c);
 return ((id>=0x94 && id<=0x98) || id==0xa3) ? id : 0;'''),
        ('nes_cart_bytes=f_size(&file)-16u;', '''nes_trainer=!!(header[6]&4);
   nes_cart_bytes=id ? f_size(&file)-16u-512u*nes_trainer : 0;'''))
    edit(src/'nes_checkpoint_host.c',('int nes_state_file_pages(','''bool nes_init_trainer(nes_state_exchange exchange,uint8_t *bytes)
{
    struct transfer t={exchange,true,false,8192};
    return nes_state_pause(exchange,NULL,NULL) && transfer_page(&t,0x1000,bytes,512);
}

int nes_state_file_pages('''))
    edit(src/'nes_checkpoint_gpio.inc',('''    if((nes_no_battery()))return nes_menu_state_resume();
    int result=nes_menu_state_io(0,true);
    return result!=NES_SAVE_IO && nes_menu_state_resume();''','''    int result=nes_no_battery()?NES_SAVE_MISSING:nes_menu_state_io(0,true);
    if(result==NES_SAVE_IO)return false;
    // Restored battery contents and full checkpoints take precedence.
    if(nes_trainer && result==NES_SAVE_MISSING){
        extern bool nes_init_trainer(nes_state_exchange,uint8_t *);
        if(load_crc(0,trainer_data,512)!=trainer_check ||
           !nes_init_trainer(checkpoint_exchange,trainer_data))return false;
    }
    return nes_menu_state_resume();'''))
    f=src/'nes_h1_stm32.c'
    s,body=f.read_text().split('#include "nes_mmc479.h"')
    s+='''#include "nes_mmc479.h"
extern uint8_t nes_trainer;
// Temporary ownership after leaving the browser and before native_frames222.
// The 7,616-byte diagnostic log occupies the other end of the sorting cache.
extern uint32_t ptrcache[];
#define trainer_data ((uint8_t *)(void *)(ptrcache+1920))
#define CART_PREFIX (16u+512u*nes_trainer)
static uint32_t trainer_check;
static bool trainer_read(FIL *file,struct nes_mcu_load_report *r,uint32_t *crc){
 if(!nes_trainer)return true;
 if(!load_read(file,trainer_data,512,r))return false;
 trainer_check=load_crc(0,trainer_data,512);
 *crc=load_crc(*crc,trainer_data,512);
 return true;
}
'''
    if mode=='debug':
        assert body.count('total+16u')==4
        body=body.replace('total+16u','total+CART_PREFIX').replace('NES_CART_BYTES+16u','NES_CART_BYTES+CART_PREFIX')
        for anchor in ('crc=load_crc(crc,header,16);','crc=load_crc(0xffffffffu,buffer,16);'):
            assert body.count(anchor)==1
            body=body.replace(anchor,anchor+'\n if(!trainer_read(&file,r,&crc))goto cleanup;')
        anchor=' if(!nes_rom_verify(io,total,sd_source,&ctx,&report->verify))'
        assert body.count(anchor)==1
        body=body.replace(anchor,' if(!trainer_read(&file,r,&ctx.crc))goto cleanup;\n'+anchor)
    else:
        edit(src/'nes_retail_preload1054.inc',('NES_CART_BYTES+16u','NES_CART_BYTES+CART_PREFIX'),
             ('crc=load_crc(crc,header,sizeof header);','crc=load_crc(crc,header,sizeof header);\n if(!trainer_read(&file,r,&crc))goto closed;'))
    f.write_bytes((s+body).encode())
    edit(src/'nes_frame900.h',('sizeof(struct log900)<=8192','sizeof(struct log900)<=7680'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    copytree(PRIOR/'m12',OUT/'m12',dirs_exist_ok=True)
    for n in ['deja.trace','deja-raw.trace','following/deja.trace','following/deja-raw.trace','deja.png','following/deja.png']:
        (OUT/n).parent.mkdir(exist_ok=True)
        (OUT/n).write_bytes((PRIOR/n).read_bytes())
    for mode in ('debug','release'):arm(mode)
