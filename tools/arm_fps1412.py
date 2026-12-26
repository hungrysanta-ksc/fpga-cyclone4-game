# SPDX-License-Identifier: MIT
"""Only the common ARM planner and packet writer. Keep the 1410 boards."""
from arm_fps1411 import OUT as LAST,edit,shutil,sys
OUT=LAST.parent/'nes-window1412'
BASE=LAST/'paint'

def tune(s,trial):
    assert trial in ('shade','tail','both','split','full','control','packed','combo','ready')
    if trial not in ('tail','control'):
        # Displaying tile zero is sufficient. Check every input map tag,
        # including the clipped column. No hidden tile gets a residency bit.
        edit(s/'nes_planner211.c',
             ('if(solid1411)p->patch_count=0;', '''if(solid1411){
  for(unsigned i=0;i<s->counts[0];i++)
   if(!tile(s,s->maps[i]&16383u,1))return fail(p,6);
  p->patch_count=0;
  groups=0;
 }'''),
             ('bool direct1275=nes_project1275(s,p,resident);','bool direct1275=groups && nes_project1275(s,p,resident);'),
             (' && !s->counts[3] && !solid1411){',' && !s->counts[3]){'),
             ('if(!solid1411)warm1391(', 'warm1391(',2),
             ('if(!solid1411)map_word185(', 'map_word185('))
    if trial in ('both','tail','full'):
        # RLE4 is checked against the entire repeated tail. High bits
        # stay a separate literal. Do not enlarge the first tile backlog.
        edit(s/'nes_native_sink165.c',
             (''' if((s->plan && s->plan->sent>2) || different1393(b+112,b+116,396))
  return span(s,4,0,b,544);
 return packet(s,2,4,0,b,112)&&packet_wire(s,8,4,112,b+112,4,400)&&packet(s,2,4,512,b+512,32);''',
              ''' if(s->plan && s->plan->sent>2)return span(s,4,0,b,544);
 unsigned at=112;
 if(different1393(b+112,b+116,396)){
  at=256;
  if(different1393(b+at,b+at+4,252))return span(s,4,0,b,544);
 }
 return span(s,4,0,b,at)&&packet_wire(s,8,4,at,b+at,4,512-at)&&packet(s,2,4,512,b+512,32);'''))
    if trial in ('split','full','combo'):
        edit(s/'nes_native_sink165.c',('section==4?(count>192?192:count)','section==4?(count>240?240:count)'))
    if trial in ('packed','combo'):
        edit(s/'nes_planner211.c',
             ('uint8_t slots[7],lines[8];','bool all_obj1412=palettes==1 && !s->patch_count;\n uint8_t slots[7],lines[8];'),
             ('uint32_t hi1393=(uint32_t)(s->raster[y]>>32);','uint32_t hi1393=(uint32_t)(s->raster[y]>>32);\n  if(!(hi1393&256u))all_obj1412=false;'),
             ('  for(unsigned f=0;f<8;f++)if(mask&(1u<<f)){','''  bool dense1412=all_obj1412 && mask==255 && (unsigned)top<=216;
  if(dense1412){
   /* A flip permutes the same eight visible rows. Account for each
    * owner and both limits once, including previously clipped objects. */
   for(unsigned y=top;y<(unsigned)top+8;y++){
    if(rank_used[y]==rank+1||++visible[y]>8)return fail(p,10);
    rank_used[y]=(uint8_t)(rank+1);
    if(++evaluation[y]>32)return fail(p,12);
   }
   masks[0]=255;
  }else for(unsigned f=0;f<8;f++)if(mask&(1u<<f)){'''),
             ('for(int y=top;y<top+8;y++)if(y>=0','if(!dense1412)for(int y=top;y<top+8;y++)if(y>=0'))
    if trial in ('packed','combo','ready','split'):
        # Make room in the 208 KiB application for the extra checks/trace.
        edit(s/'stm32f4xx/sdnative.c',
             ('send_command_fast error: buf is null but data transfer expected.', 'SD: null data buf'),
             ('missing start bit in CRC status response...', 'SD: no CRC start'),
             ('card seems to be sending data, attempting deselect','SD: busy, deselect'))
        edit(s/'sort.c',('more than %d dir entries, doing slower in-place sort','dir >%d: sorting in place'))
        if s.parent.parent.name=='debug':
            edit(s/'nes_native_runtime165.c',('1 ? 10 : (last1374>>7)', '1 ? 10 : last1374-3050u<65u ? 11 : (last1374>>7)'))

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        tune(s,root.name)
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1411',key+b'1412')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':prepare(OUT/sys.argv[1])
