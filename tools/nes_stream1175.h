/* SPDX-License-Identifier: MIT
 * Keep CS selected across the command, optional header and immutable
 * payload spans. All objects live until the last RX byte is drained. */
extern unsigned output_size285;
unsigned send1174(unsigned op,unsigned generation,unsigned seq,unsigned size) {
    if (blocked || ordinal!=26 || op!=serial_phase || op>4 || !idle()) return 0;
    const uint8_t cmd[4]={op==3?0xe9:0xe1,capture_id>>8,capture_id,op};
    uint16_t hdr[8];
    const uint8_t *first=0,*second=0;
    unsigned len=size;
    if (op<2) {
        unsigned bytes=op?21:116;
        if (size!=16+bytes) return 0;
        hdr[0]=op?0x502:0x409;hdr[1]=seq;
        hdr[2]=(patch1172[112]|(patch1172[113]<<8))+2;
        hdr[3]=hdr[5]=hdr[7]=0;
        hdr[4]=generation;hdr[6]=bytes;
        first=(const uint8_t *)hdr;
        len=sizeof hdr;
        second=patch1172+(op?116:0);
    } else if (op==2) {
        unsigned words=wire1166[3]&0x7fff,runs=check1166[3]&0x7fff;
        len=8+4*words;
        if (!words || words>38 || !runs || runs>24 ||
            size!=len+8+2*(words+runs)) return 0;
        first=(const uint8_t *)wire1166;
        second=(const uint8_t *)check1166;
    } else if (op==3) {
        if (!size || size>292 || size!=output_size285) return 0;
        first=output285;
    } else if (size) return 0;
    if (!chain(cmd,0,4+size,0,first,len,second)) return 0;
    ++serial_phase;
    return 1;
}
