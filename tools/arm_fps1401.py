# SPDX-License-Identifier: MIT
"""Bounded input and receipt polling for the shared ARM path."""
from prepare_fps1401 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
def prepare(root):
    # Same 1398 output scheduling, no map edge waits or tile reservation.
    if root.name not in ('small','smallpace','smallfrontgap','smallfrontpacegap'):
        raise ValueError('Use one of the four 1401 comparisons')
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1398',key+b'1401')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        rt=s/'nes_native_runtime165.c'
        if 'pace' in root.name:
            # Only an empty foreground D0. No change to the STOP guard.
            edit(rt,('<84u*56u','<84u*96u'))
        if 'gap' in root.name:
            # SPI returns D2 before the encoder can offer the next map block.
            # Spend only the unused part of the interval after verified lookup.
            # A stopped DWT cannot spin forever. D0 token and CRC remain mandatory.
            native=s/'nes_native165.c'
            edit(native,('if(!s->next_kind && !s->wide && !prepare1287(s,s->at[0]))return fail(s,34);',
                 '''if(!s->next_kind && !s->wide){
  uint32_t mark=nes_cost471_now();
  if(!prepare1287(s,s->at[0]))return fail(s,34);
  if(nes_cost471_available){
   for(unsigned i=0;i<256 && (uint32_t)(nes_cost471_now()-mark)<84u*29u;i++){}
  }
 }'''))
            if 'front' in root.name:
                # Do not consume time borrowed from a live SEAL or output credit.
                edit(native, ('nes_native165_transfer_fn fn,void *ctx){\n if(!s||!fn||s->state==NES_NATIVE165_FAILED',
                              'nes_native165_transfer_fn fn,void *ctx,bool foreground){\n if(!s||!fn||s->state==NES_NATIVE165_FAILED'),
                             ('if(nes_cost471_available){','if(foreground && nes_cost471_available){'))
                edit(s/'nes_native165.h', ('nes_native165_poll(struct nes_native165 *,nes_native165_transfer_fn,void *);',
                                         'nes_native165_poll(struct nes_native165 *,nes_native165_transfer_fn,void *,bool);'))
                data=rt.read_bytes()
                poll=b'nes_native165_poll(r,transfer,s)'
                assert data.count(poll)==3
                rt.write_bytes(data.replace(poll,poll[:-1]+b',false)',1).replace(poll,poll[:-1]+b',true)'))
        if 'small' in root.name:
            # Compact only UART diagnostics. No SD log schema or bitstream change.
            edit(s/'fpga.c',('fpga_pgm: configuring FPGA, attempts left: %d','FPGA tries left %d'),
                 ('fpga_pgm: %d bytes programmed','FPGA %d B'),
                 ('fpga_pgm: FPGA failed to configure after %d tries.','FPGA config failed x%d'),
                 ('fpga_rompgm: %d bytes programmed','ROM FPGA %d B'),
                 ('fpga_pgm: no response from FPGA trying to initiate configuration!', 'FPGA config no response!'))
            (s/'fpga.c').touch()
        if 'small' in root.name:
            edit(s/'fpga.c',('fpga_pgm: PROGB is stuck high!','FPGA PROGB high!'),
                 ('fpga_pgm: DONE is stuck high!','FPGA DONE high!'),
                 ('fpga_pgm: no DONE from FPGA! Retrying','FPGA no DONE; retry'))
            (s/'fpga.c').touch()
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
