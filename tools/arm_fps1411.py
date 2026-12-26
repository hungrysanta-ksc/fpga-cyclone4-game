# SPDX-License-Identifier: MIT
"""Compare ARM planning for dense map transitions on top of the 1410 compatibility firmware."""
from play_fps1410 import OUT as BASE,sys
OUT=BASE.parent/"nes-window1411"
from prepare_boards1311 import edit,shutil

def tune(s,trial):
    if trial=="control":return
    if trial in ("solid","paint"):
        # Only an already validated single palette, without a sprite or
        # plane exception. Flat1378 has tested every composited pixel.
        edit(s/'nes_planner211.c',('retry1158:', '''bool solid1411=!wave && !s->counts[2] && !s->counts[3] && palettes==1 &&
     (!s->patch_count || flat1378) && !different1393(s->palette,s->palette+1,15);
retry1158:'''))
        if trial=="solid":
            edit(s/'nes_planner211.c',('  /* SXROM can return','''  if(solid1411 && prior_fine==7 && !fy &&
     column225(s->raster[y])==column225(s->raster[first[groups-1]]) &&
     !different1393(s->maps+g*33,s->maps+(s->rows[first[groups-1]]>>3)*33,66))split=false;
  /* SXROM can return'''))
            return
        # Keep the exact allocation and ordinary tile write path. A single
        # zero row can be read for all 224 lines. Never mark the invisible
        # map as sent. Full old-bank debt still has to reach the other bank.
        edit(s/'nes_planner211.c',
             ('if(backdrop_used)for(', 'if(backdrop_used || solid1411)for('),
             ('if(flat1378 && !compact1158 && groups<32){','if(solid1411)p->patch_count=0;\n else if(flat1378 && !compact1158 && groups<32){'),
             ('if(width1306==32 && !s->counts[3])','if(width1306==32 && !s->counts[3] && !solid1411)'),
             ('    warm1391(p,','    if(!solid1411)warm1391(p,',2),
             ('  map_word185(p,at,slot','  if(!solid1411)map_word185(p,at,slot'),
             (' unsigned at=0;\n for(unsigned y=0;y<224;){',''' if(solid1411){
  for(unsigned y=0;y<224;y++){
   p->hofs[y]=0;p->vofs[y]=247-(y&~7u);
  }
 }
 unsigned at=0;
 for(unsigned y=0;y<224;){'''))
        # UART only. Leave on-screen text, routes, SD files and arguments intact.
        edit(s/'main.c',('Selected name: %s','ROM %s',4),('Autoboot fav %s','Fav %s'),('Clear autoboot ROM','Auto off'),('Autobooting: %s','Auto %s'),('unknown cmd: %','cmd? %',2),('loaded %lu bytes','%lu B'))
        edit(s/'memory.c',(' file_offset=0x%lx',' f%lx'),(' romslot=0x%lx',' r%lx'),('%u ticks total','%u ticks'),('SRM file: %s','SRM %s'),('%s missing, migrate %s','%s <- %s'),('SRAM open %s err%d','SRM %s e%d'))
        for name in ('main.c','memory.c'):(s/name).touch()
        return
    assert trial in ("fold","band")
    # A new fine-Y cycle in the same run can use the preceding map row.
    # Identical tags AND attributes across all 33 cells, the same layer
    # palette and coarse X, no per-cell plane, wave or raw scanline inside the group.
    # The regular scroll writer still emits the fine X and Y on every line.
    cond={"fold":" && !s->patch_count","band":""}[trial]
    edit(s/'nes_planner211.c',('  /* SXROM can return', """  if(!wave && !s->counts[3] && prior_fine==7 && !fy &&
     e==bank[groups-1] && column225(s->raster[y])==column225(s->raster[first[groups-1]])"""+cond+""" &&
     !different1393(s->maps+g*33,s->maps+(s->rows[first[groups-1]]>>3)*33,66))split=false;
  /* SXROM can return"""))

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/'arm01'/mode/'link',link)
        src=link/'src'
        tune(src,root.name)
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=src/name
                data=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(key+b'1410',key+b'1411')
                assert data!=f.read_bytes()
                f.write_bytes(data)
        for f in src.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
