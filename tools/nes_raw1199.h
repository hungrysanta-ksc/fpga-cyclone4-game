/* SPDX-License-Identifier: MIT
 * Input colors were independently validated as 0..63. The raw SNES palette
 * starts at color 64, so planes 6 and 7 are constant one and zero.
 */
/* Assemble two planes in the low/high byte lanes. Higher shift residue is
 * deliberately discarded on the byte stores; the lanes cannot overlap.
 * Only the selected fine row is written, including its two constant planes.
 */
static void raw1199(uint8_t *chr,const uint8_t *pixels,unsigned slot){
    uint8_t *out=chr+slot*2;
    for(unsigned tile=0;tile<32;tile++,out+=64){
        unsigned lo=0,mid=0,hi=0;
        for(unsigned x=0;x<8;x++){
            unsigned p=*pixels++;
            lo=(lo<<1)|(p&1)|((p&2)<<7);
            mid=(mid<<1)|((p>>2)&1)|((p&8)<<5);
            hi=(hi<<1)|((p>>4)&1)|((p&32)<<3);
        }
        out[0]=(uint8_t)lo;out[1]=(uint8_t)(lo>>8);
        out[16]=(uint8_t)mid;out[17]=(uint8_t)(mid>>8);
        out[32]=(uint8_t)hi;out[33]=(uint8_t)(hi>>8);
        out[48]=255;out[49]=0;
    }
}
