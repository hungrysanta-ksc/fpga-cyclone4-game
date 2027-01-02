# SPDX-License-Identifier: MIT
"""1489. Keep the 1488 planner, change checked input/output scheduling."""
from arm_fps1488 import OUT as PRIOR, edit, copytree, copyfile, patch, review
import sys
OUT=PRIOR.parent/'nes-window1489'

def timing(src):
    edit(src/'nes_checkpoint112.c',('1488','1489',2))
    edit(src/'nes_runtime_board165.inc',('buf[1]=1488;', 'buf[1]=1489;'),
         ('memcpy(buf+98,nes_cost474_waits,72);','/* 98..115 hold the two input/SEAL summaries. */'))
    (src/'nes_h1_stm32.c').touch()
    edit(src/'nes_native_runtime165.c',
         ('memset(ptrcache+1760','memset(ptrcache+98,0,72);\n  memset(ptrcache+1760'),
         ('ptrcache[1857]=nes_cost471_now();','ptrcache[1857]=nes_cost471_now();ptrcache[80]=ptrcache[81]=0;'),
         ('if(opcode==0xd2 && s->receiver','''/* Header scratch beyond the 289-byte density grid. Only a
   * displayed generation contributes, after CRC and token checks. */
  if(ok && opcode==0xd2 && n==8 && ptrcache[81]<3)
   ptrcache[80]|=(uint32_t)(rx[5]>>1)<<(7*ptrcache[81]++);
  if(opcode==0xd2 && s->receiver'''),
         ('uint32_t first1310=ptrcache[1857],last1310=ptrcache[1858];','''uint32_t first1310=ptrcache[1857];
  /* Capture now. wait634 can start a new D1 before this final E0. */
  uint32_t stamp1489=!movement_slot && ptrcache[81]==3?ptrcache[80]:0x1fffffu;
  if(!movement_slot)ptrcache[82]=ptrcache[83]=0;'''),
         ('if(!movement_slot)ptrcache[1859]=nes_cost471_now();','if(!movement_slot){ptrcache[1859]=nes_cost471_now();ptrcache[82]=ptrcache[83]=0;}'),
         ('--s->prefetch_left;progress=true;', '''--s->prefetch_left;progress=true;
   if(!movement_slot && reason==2)ptrcache[82]++;'''),
         ('bool retry1308=reason==2 && !progress;', '''if(!movement_slot && reason==2)ptrcache[83]++;
 bool retry1308=reason==2 && !progress;'''),
         ('peak[6]=last1310-prev;', 'peak[6]=stamp1489;'),
         ('unsigned frame=s->frames-1;', '''/* normal and >60ms displays, independent censored counts */
    uint32_t *agg=ptrcache+98+9*(now-prev>5040000u);
    agg[0]++;
    for(unsigned j=0;j<3;j++){
     unsigned age=(stamp1489>>(7*j))&127;
     if(age!=127){agg[1+j]++;agg[4+j]+=age;}
    }
    agg[7]+=(now-ptrcache[1859])>>8;
    unsigned blocks=(agg[8]&65535u)+ptrcache[82];
    unsigned retries=(agg[8]>>16)+ptrcache[83];
    agg[8]=(blocks>65535?65535:blocks) | ((retries>65535?65535:retries)<<16);
    unsigned frame=s->frames-1;'''))

def prepare(trial='fixed'):
    dst=OUT/trial
    for mode in ('release','debug'):
        src=dst/mode/'link/src'
        prior=PRIOR/'fixed'/mode/'link'
        if not src.exists():copytree(prior,src.parent)
        for name in ('nes_checkpoint112.c','nes_runtime_board165.inc','nes_native_runtime165.c','nes_native_sink165.c'):
            copyfile(prior/'src'/name,src/name)
        if mode=='debug':timing(src)
        edit(src/'nes_native_runtime165.c',
            ('bool retry1308=', '''/* Regular warm ROM with substantial OAM. Let E0 take the bus
  * after three checked blocks, then after pairs while ACK is pending. */
 bool overlap1489=!wide && s->plan.bank_history==2 && s->video->objects>=40;
 bool retry1308='''),
            ('wide?40:17','wide?40:overlap1489?25:17'),
            ('if(reason!=2 || (wide', '''if(reason!=2 || (overlap1489 && s->prefetch_left<=22 && !(s->prefetch_left&1)) || (wide'''),
            ('84u*80u','84u*(overlap1489?40u:80u)'),
            ('84u*56u','84u*(s->frames?28u:56u)'),
            (' if(r->state==NES_NATIVE165_COMPLETE){\n  r->ready183','ready1489:\n if(r->state==NES_NATIVE165_COMPLETE){\n  r->ready183'),
            ('if(r->state>NES_NATIVE165_RECEIVING)break;', '''/* Only foreground can issue D3. Do not defer the release
    * to another outer step after the last checked D2/D0. */
   if(r->state==NES_NATIVE165_COMPLETE && s->frames)goto ready1489;
   if(r->state>NES_NATIVE165_RECEIVING)break;'''))
        if trial not in ('input','timing'):
            edit(src/'nes_native_runtime165.c',
                 ('if(s->plan.bank_history==1 && s->plan.count==1 && s->plan.buffer[4]==0x82 &&',
                  '''/* Warm ROM with an actual OBJ request. A retained blank
  * in the target bank needs no producer job, queue head or VRAM DMA.
  * Keep ZERO on cold banks and when it is the only command. */
 if((s->plan.bank_history==1 || (s->plan.bank_history==2 && q->kind==1 && !s->plan.sent)) &&
    s->plan.count==1 && s->plan.buffer[4]==0x82 &&'''))
        if trial!='input':
            edit(src/'nes_native_sink165.c',
                ('op==3?NES_FINAL553:section==2?', '''(op==3 || (section==5 && op==2 && s->plan->bank_history==2 &&
       s->plan->sent>4 && s->plan->ending))?NES_FINAL553:section==2?'''))
    copyfile(PRIOR/'fixed/selectors.json',dst/'selectors.json')

if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    elif sys.argv[1]=='prepare':prepare(sys.argv[2])
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
