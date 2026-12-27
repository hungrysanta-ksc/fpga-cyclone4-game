# SPDX-License-Identifier: MIT
"""Isolate flash packing from Y relocation. Both trials start from unmodified 1429."""
from pathlib import Path
import shutil
import sys
from prepare_fps1429 import ARM as BASE, OUT as PRIOR, PROBES, MODES, edit
from mini_fps1430 import generate

OUT=PROBES/'nes-window1430'
ARM=OUT/'motion'
ABSOLUTE=OUT/'shared'
PACK=OUT/'pack'
# Retain the original serial clock macro. Only the embedded mini loader
# uses this table. The card stream and the boot ROM retain the RLE API.
READER=r'''static inline unsigned mini_nibble(unsigned *pos) {
  unsigned k=(*pos)++;
  return (mini_packed[k>>1] >> ((k&1)*4)) & 15;
}

static uint8_t mini_byte(unsigned *pos) {
  unsigned k=mini_nibble(pos);
  if(k<10)return mini_table[k];
  if(k<15)return mini_table[10+(k-10)*16+mini_nibble(pos)];
  unsigned hi=mini_nibble(pos);
  return (hi<<4)|mini_nibble(pos);
}

'''
SEND=r'''    /* Packed RLE without the legacy EOF sentinel. Retry from nibble zero. */
    unsigned pos=0;
    printf("cfg %d\n", MINI_RLE_SIZE);
    FPGA_DIN_MASK();
    while(pos<MINI_NIBBLES) {
      unsigned kind=mini_byte(&pos);
      data=kind;
      unsigned run=1;
      if(kind==RLE_RUN || kind==RLE_RUNLONG || kind==RLE_ESC) {
        data=mini_byte(&pos);
        if(kind!=RLE_ESC)run=mini_byte(&pos);
        if(kind==RLE_RUNLONG)run|=mini_byte(&pos)<<8;
      }
      i+=run;
      while(run--) {
        FPGA_SEND_BYTE_SERIAL(data);
      }
    }
'''


def compact(src):
    make=src/'Makefile'
    edit(make,('$(OBJDIR)/cfgware.h: $(CONFIG_CFGWARE) |',
               'PYTHON1430 ?= python\r\n$(OBJDIR)/cfgware.h: $(CONFIG_CFGWARE) mini_fps1430.py |'),
         ('BIN2C $(CONFIG_CFGWARE)','PACK $(CONFIG_CFGWARE)'),
         ('$(BIN2C) "$(CONFIG_CFGWARE)" cfgware > $(OBJDIR)/cfgware.h',
          '$(PYTHON1430) mini_fps1430.py "$(CONFIG_CFGWARE)" $(OBJDIR)/cfgware.h'))
    shutil.copyfile(Path(__file__).with_name('mini_fps1430.py'),src/'mini_fps1430.py')
    generate(src.parent/'verilog/sd2snes_mini/fpga_mini.bi3',src/'obj-nes-100/cfgware.h')
    f=src/'fpga.c'
    raw=f.read_bytes()
    begin=raw.index(b'void fpga_rompgm()')
    start=raw.index(b'    /* open configware file */',begin)
    end=raw.index(b'    FPGA_DIN_UNMASK();',start)
    assert b'rle_mem_init(cfgware, sizeof(cfgware));' in raw[start:end]
    f.write_bytes(raw[:begin]+READER.encode()+raw[begin:start]+SEND.encode()+raw[end:])


def expand(src):
    # CS1, MN4 and AXD share the 32-row physical tilemap. Leave irregular
    # rows, raw additions, waves and the compact retry on the old planner.
    edit(src/'nes_planner211.c',
         ('(nes_board_id==0xa7 || nes_board_id==0x81) && !s->counts[3]',
          '''(nes_board_id==0x81 || nes_board_id==0x82 || nes_board_id==0x94 ||
     (unsigned)(nes_board_id-0x97)<2u || nes_board_id==0x9b ||
     (unsigned)(nes_board_id-0x9d)<2u || nes_board_id==0xa4 ||
     nes_board_id==0xa7 || (unsigned)(nes_board_id-0xad)<4u) &&
    !wave && !compact1158 && !s->counts[3]'''))
    # MN4 now contains the 65816 release handshake. Probe/load stay under RESET.
    edit(src/'nes_checkpoint_gpio.inc',
         ('nes_board_id==0x9b || nes_board_id==0xc4);',
          '''nes_board_id==0x9b || nes_board_id==0xc4 ||
                       (unsigned)(nes_board_id-0x97)<2u || nes_board_id==0x9e || nes_board_id==0xa7);'''))


def build(trial):
    assert trial in ('pack','shared','relative','motion')
    for mode in MODES:
        dst=OUT/trial/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        compact(src)
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_budget210.c',1),('nes_checkpoint112.c',2)]:
                edit(src/name,('1429','1430',n))
        if trial!='pack':
            expand(src)
        if trial=='relative':
            edit(src/'nes_planner211.c',
                 ('  if(origin==29 && resident->prev1429==1)',
                  '''  /* Anchor new profiles at physical row zero. Pure X scroll must
   * not dirty both pages merely because the top row is not Y=0. */
  if(!resident->prev1429 && nes_board_id!=0x81 && nes_board_id!=0xa7)
   resident->bias1429=(32u-origin)&31;
  if(origin==29 && resident->prev1429==1)'''))
        if trial=='motion':
            edit(src/'nes_planner211.c',
                 ('  if(origin==29 && resident->prev1429==1)',
                  """  /* On new profiles follow adjacent rows only. A jump across
   * scenes must not bias the next horizontal scroll. Keep the two
   * original ring profiles and the explicit 29/0 edges unchanged. */
  if(nes_board_id!=0x81 && nes_board_id!=0xa7 &&
     (!resident->prev1429 || ((unsigned)(resident->prev1429-origin)>2u &&
      !(origin==29 && resident->prev1429==1) &&
      !(origin==0 && resident->prev1429==30))))
   resident->bias1429=(32u-origin)&31;
  if(origin==29 && resident->prev1429==1)"""))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    build(sys.argv[1])
