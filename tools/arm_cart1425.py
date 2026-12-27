# SPDX-License-Identifier: MIT
"""Grow the bounded common physical tag cache without growing the video workspace."""
import shutil
from play_cart1424 import OUT as PREV, REPO

BASE = PREV/'arm06'
OUT = PREV.parent/'nes-window1425'
ARM = OUT/'arm04'


def extend(src):
    def edit(name, old, new, count=1):
        path = src/name
        s = path.read_text()
        assert s.count(old) == count, (path, old)
        path.write_bytes(s.replace(old, new).encode())

    h = 'nes_native165.h'
    edit(h, 'struct nes_native165 {', """#define NES_PHYSICAL1425 768u
_Static_assert(NES_PHYSICAL1425%4==0 && NES_PHYSICAL1425<1024,"directory must have an empty entry");
struct nes_native165 {""")
    edit(h, 'physical[512]; uint8_t usage[128]', 'physical[NES_PHYSICAL1425]; uint8_t usage[NES_PHYSICAL1425/4]')
    edit('nes_native165.c','ntiles>=512','ntiles>=NES_PHYSICAL1425')
    edit('nes_native165.c','id>=512','id>=NES_PHYSICAL1425')
    plan = 'nes_planner211.c'
    edit(plan, 's->ntiles>512', 's->ntiles>NES_PHYSICAL1425')
    # Only a fully transparent BG may use the reserved backdrop row.
    # A sprite-only row carries its left-edge visibility in bit 2.
    edit(plan,'/* Mask 0x10 retains OBJ', '/* Masks 0x10 and 0x14 retain OBJ')
    edit(plan,'return ((uint8_t)(s->raster[y]>>36)&0xef)==0 && !patched(s,y);',
         '''unsigned mask=(uint8_t)(s->raster[y]>>36);
 return (!mask || (mask&0xfb)==0x10) && !patched(s,y);''')
    edit(plan,'fallback=0x1a;', 'fallback=0x1a|((s->raster[first_normal]>>36)&4);')
    edit(plan,'The optional OBJ layer requires left-edge clipping.', 'The OBJ left edge must match the display mask.')
    edit(plan,'&& (p->display_mask&4))return fail(p,3);',
         '&& (((s->raster[y]>>36)^p->display_mask)&4))return fail(p,3);')
    # BG keys are dead before the first OBJ lookup. Rank scratch occupies
    # bytes 0..863. Later sink packing uses 4096.. and 6144.. after OBJ.
    edit('nes_native_video165.h', '} patch;};uint32_t obj_keys[128];',
         '} patch;struct {uint8_t reserved1425[3072];uint32_t obj_keys[128];};};')
    edit('nes_native_video165.h', '/* kind0=BG', """/* Before scroll emission and palette fill, borrow both byte ranges
 * for the slot cache. Address the enclosing object, not past cgram[]. */
_Static_assert(offsetof(struct nes_native_video165,hdma)==offsetof(struct nes_native_video165,cgram)+512 &&
               2*NES_PHYSICAL1425<=512+1121,"BG scratch capacity");
static inline uint8_t *nes_slots1425(struct nes_native_video165 *v){
 return (uint8_t *)v+offsetof(struct nes_native_video165,cgram);
}
/* kind0=BG""")
    edit('nes_resident211.c', 'memcpy(v->hdma,v->bg_keys,2*s->ntiles)', 'memcpy(nes_slots1425(v),v->bg_keys,2*s->ntiles)')
    edit(plan, 'p->hdma+2*tag', 'nes_slots1425(p)+2*tag', 2)
    marker = '/* CGRAM becomes the palette only after the final OBJ ACK. */'
    edit(plan, marker, marker+'\n memset(p->cgram,0,sizeof(p->cgram));')


def stage(arm=ARM):
    for mode in ('debug','release'):
        root = arm/mode/'link'
        shutil.copytree(BASE/mode/'link', root)
        extend(root/'src')
        markers = (('nes_runtime_board165.inc',1),('nes_budget210.c',1),('nes_checkpoint112.c',2))
        for name,count in markers if mode=='debug' else ():
            f = root/'src'/name
            data = f.read_bytes()
            assert data.count(b'1424') == count
            f.write_bytes(data.replace(b'1424',b'1425'))
        for src in (root/'src').glob('nes_*.c'):
            src.touch()


if __name__=='__main__':
    stage()
