# SPDX-License-Identifier: MIT
"""Late group bounds for an ordered, fixed length row prefix."""
from pathlib import Path
import sys
from stage_nes_service1217 import stage as prior,run,once


def stage(source,out):
    prior(source,out)
    s=out.read_text()
    marker="  if(s->state==NES_NATIVE165_RECEIVING && !s->counts[1] &&\n     tag!=65535"
    s=once(s,marker,"""  if(s->state==NES_NATIVE165_RECEIVING && !s->counts[1] && (tag&0xff00)==0xe100){
   unsigned start=s->at[1];
   if(gen!=s->generation || s->at[0] || start>=160 || tag!=0xe108u+start || n-pos<8)
    return fail(s,36);
   memcpy(s->rows+start,p+pos,8);
   s->at[1]+=8;s->records+=8;pos+=8;continue;
  }
"""+marker)
    marker="   unsigned count=g*33,received=s->at[0];"
    s=once(s,marker,marker+"""
   if(s->at[1] && s->at[1]!=160)return fail(s,36);
   for(unsigned i=0;i<s->at[1];i++)if((s->rows[i]>>3)>=g)return fail(s,10);""")
    s=once(s,"if(received || s->records || s->next_kind","if(received || s->records!=s->at[1] || s->next_kind")
    # Only before the header or during the row/count gap. Never defer
    # consumption of a cached positive status or the D2 retirement check.
    wait="(s->state==NES_NATIVE165_IDLE || (s->state==NES_NATIVE165_RECEIVING && !s->counts[1] && s->at[1]==160))"
    s=once(s,"s->state==NES_NATIVE165_IDLE && !s->ready183",wait+" && !s->ready183")
    s=once(s,"if(s->state==NES_NATIVE165_IDLE){\n   uint32_t since","if("+wait+"){\n   uint32_t since")
    s=once(s,"s->status183[0]=128;","s->status183[0]=255;")
    out.write_text(once(s,"<16384u","<32768u"))
    rt=out.with_name("nes_native_runtime165.c")
    rt.write_text(rt.read_text().replace("11200-age","22400-age").replace("age<11200","age<22400"))


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
