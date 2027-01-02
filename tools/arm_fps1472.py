# SPDX-License-Identifier: MIT
from rtl_fps1472 import BASE,OUT
from prepare_boards1311 import edit
from shutil import copytree,copyfile
from unittest.mock import patch
import sys,check_review1468 as review

def index(p):
    # Zero-terminated collision chains, checked by the complete 13-bit position.
    # 128 entries maximum. Scratch is never needed by a published OAM table.
    text=p.read_text()
    a=text.index('static unsigned fine(')
    b=text.index('/* A split line',a)
    text=text[:a]+'''/* The planner cleared OAM before building the map. Use its first 384
 * bytes until OBJ production. No output packet can refer to the scratch. */
static unsigned find1472(const struct nes_native165 *s,const uint8_t *index,unsigned pos){
 for(unsigned n=index[pos&255];n;n=index[255+n]){
  uint32_t e=s->exceptions[n-1];
  if(((e>>6)&8191)==pos)return n;
 }
 return 0;
}
static unsigned fine(const struct nes_native165 *s,const uint8_t *index,unsigned y,unsigned x,bool low){
 if(s->counts[3]){
  unsigned n=find1472(s,index,33*y+x);
  if(n)return (s->exceptions[n-1]>>(low?0:3))&7;
 }
 return s->rows[y]&7;
}
'''+text[b:]
    assert text.count('fine(s,y,')==5
    text=text.replace('fine(s,y,','fine(s,p->oam,y,')
    a=text.index('  for(unsigned j=0;j<i;j++)if(((s->exceptions')
    b=text.index('\n',a)
    text=text[:a]+'''  unsigned pos=(v>>6)&8191;
  if(find1472(s,p->oam,pos))return fail(p,4);
  p->oam[256+i]=p->oam[pos&255];
  p->oam[pos&255]=(uint8_t)(i+1);'''+text[b:]
    p.write_bytes(text.encode())
    edit(p,('packed1466:\n {','packed1466:\n {\n if(s->counts[3])memset(p->oam,0,384);'))

def prepare(trial):
    root=OUT/trial
    for mode in ['release','debug']:
        src=root/mode/'link/src'
        copytree(BASE/'trial'/mode/'link',src.parent)
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/n,('1471','1472',c))
        index(src/'nes_planner211.c')
        if trial!='hash':wave(src/'nes_planner211.c')
        if trial=='final':anchor(src/'nes_planner211.c')
        for f in src.glob('nes_*.c'):f.touch()
    copyfile(BASE/'trial/selectors.json',root/'selectors.json')

def wave(p):
    # Bucket the original entries in input order, including x==32 in bucket zero.
    edit(p,('  p->oam[pos&255]=(uint8_t)(i+1);',"""  p->oam[pos&255]=(uint8_t)(i+1);
  unsigned j=s->counts[3]-1-i;
  unsigned bucket=512+((((s->exceptions[j]>>6)&8191)%33)&31);
  p->oam[384+j]=p->oam[bucket];p->oam[bucket]=j+1;"""),
         ('  for(unsigned i=0;i<s->counts[3];i++){\n   uint32_t e=s->exceptions[i];unsigned low_tag',
          """  for(unsigned n=p->oam[512+(x&31)];n;n=p->oam[383+n]){
   unsigned i=n-1;
   uint32_t e=s->exceptions[i];unsigned low_tag"""),
         ('memset(p->oam,0,384);','memset(p->oam,0,sizeof p->oam);'),
         ('its first 384','all 544'))

def anchor(p):
    mark=' p->groups=(uint8_t)groups;p->bg_count=1;'
    edit(p,(mark,""" /* Give each complete screen band a stable physical row, keeping
  * the short split fragments after it. Only reorder dense, monotone
  * producers before the first map offer. Each source interval, palette
  * and both page origins remain together. Downgrade on any missing band. */
 if(groups>28 && !compact1158 && !regular1433 && !fixed1444 && !backdrop_used &&
    !anchored1446 && bridge1455==32 && gap1378==32 && !origin && s->patch_count>=2){
  uint8_t *order=p->hdma;
  memset(order,255,28);
  unsigned tail=28;
  unsigned bands=0;
  for(unsigned i=0;i<groups;i++){
   unsigned band=(first[i]+end[i]-1)>>4;
   unsigned prev=order[band];
   if(prev==255){order[band]=i;bands++;}
   else {
    if(tail==groups)break;
    if(end[prev]-first[prev]<end[i]-first[i])order[band]=i;
    order[tail++]=order[band]==i?prev:i;
   }
  }
  if(tail==groups && bands==28){
   for(unsigned i=0;i<groups;i++){
    unsigned j=order[i];
    order[32+i]=first[j];order[64+i]=end[j];order[96+i]=bank[j];
    for(unsigned y=first[j];y<end[j];y++)
     p->vofs[y]=(p->vofs[y]+8*(i-j))&1023;
   }
   memcpy(first,order+32,groups);memcpy(end,order+64,groups);memcpy(bank,order+96,groups);
  }
  memset(order,0,128);
 }
"""+mark))

if __name__=='__main__':
    if len(sys.argv)==2:prepare(sys.argv[1])
    else:
        with patch.object(review,'OUT',OUT):review.check(*sys.argv[1:])
