# SPDX-License-Identifier: MIT
from prepare_boards1311 import edit
from test_boards1350 import BASE,OUT,PRIOR,TREE
import shutil,sys,re


def board(root,tight=True,compact_y=True):
    # A scroll split can expose a translated window within a single tile row.
    # Compare every tag and both palette bits to a frozen reference, including
    # every visible guard. Columns 1..31 repeat over 33..63 on the other SNES page.
    shutil.copytree(BASE,root/TREE)
    edit(root/TREE/'nes_native_frame201.sv',
         ('nes_native_compact181 compact(','''wire [4:0] walk;
 nes_native_compact181 compact(.scroll_pixel(fine_x),.walk(walk),.x_coarse(scroll_v[4:0]),.prefetch(ppu_ce && dot==321),'''),
         ('nes_native_raster181 raster(', 'nes_native_raster181 raster(.walk(walk),'))
    edit(root/TREE/'nes_native_raster181.sv',
         ('module nes_native_raster181(', 'module nes_native_raster181(input wire [4:0] walk,'),
         ('line_mode,line_fine,line_t,line_v',"line_mode,line_fine,10'd0,walk,line_v"))
    edit(root/TREE/'nes_native_compact181.sv',
         ('input wire [2:0] next_rank,','''input wire [2:0] next_rank,
 input wire [2:0] scroll_pixel,input wire prefetch,input wire [4:0] x_coarse,output wire [4:0] walk,'''),
         ("localparam [10:0] SCRATCH=11'd1088;",'''reg bank;
 reg [4:0] start_x,current_x;
 wire [4:0] shift=current_x-start_x;
 reg special;
 wire changed;
'''),
         ('wire changed=different', '''assign changed=(shift!=0 && (special || exception_count!=exception_base)) || different'''),
         ('wire [5:0] selected_group=', '''assign walk=changed?5'd0:shift;
 wire [5:0] selected_group='''),
         ('different<=different || previous_value!=cell_value;',
          '''// At zero fine X the 33rd cell starts at pixel 256. A change
       // of fine X within a line is already handled by the raw raster check.
       different<=different || (previous_value!=cell_value &&
         !(column==32 && shift!=0 && scroll_pixel==0));'''),
         ('assign row_needs_patch=row_bad', '''assign row_needs_patch=(group_count==32 && changed && !empty_row) || (previous_valid && different && row_fine==7 && last_fine==6) || row_bad'''),
         (' always @(posedge clk) if(!reset && !release_scene && commit_row', ''' wire [4:0] aligned_x=next_column[4:0]+shift;
 wire [5:0] reference_x=shift==0 ? next_column : {aligned_x==0,aligned_x};
 wire [10:0] lookup=commit_row ? {4'b1001,bank,6'd0} :
                      {4'b1001,!bank,copy_busy ? next_column : reference_x};
 always @(posedge clk)begin
   if(reset || release_scene || starting)begin
     bank<=0;start_x<=0;current_x<=0;special<=0;
   end else begin
     if(prefetch)current_x<=x_coarse;
     if(commit_row && !row_patched && !empty_row && changed)begin
       bank<=!bank;start_x<=current_x;
       special<=exception_base!=exception_count;
     end
   end
 end
 always @(posedge clk) if(!reset && !release_scene && commit_row'''),
         ('SCRATCH+column',"{4'b1001,bank,column}"),('SCRATCH+next_column','lookup'))
    if compact_y:
        # ARM takes Y from the validated per-line indices. Only the X
        # placement is consumed from v. Identical descriptors now use the
        # ordinary exact-repeat packet, no PPU Y incrementer is needed.
        edit(root/TREE/'nes_native_raster181.sv',
             ("10'd0,walk,line_v};","10'd0,walk,4'd0,line_v[10],5'd0,line_v[4:0]};"))
        export=root/TREE/'nes_native_export203.sv'
        e=export.read_bytes().decode()
        start=e.index('end else if(query_kind==4)begin')
        edit(export,(e[e.index('reg [14:0] scroll_next;'):e.index('endfunction')+11],''),
             ('scroll_next<=0;', ''),
             (' || (query_kind==4 && pack_count!=1 && !map_repeat)',''),
             (e[start:e.index('end else if(pack_count==0)begin',start)],''))
    if tight:
        # The first fit missed setup on this cross-clock control by 0.191 ns.
        # Give the fitter a stricter target (original 5.952 ns). Keep hold.
        with (root/TREE/'board.sdc').open('a') as fp:
            fp.write("""
set restart1350 [cdc181_exact {nes_live_joint:core|nes_domain_reset124:diagnostic_release|release_reset[1]}]
set menu1350 [cdc181_exact {nes_screen_status151:screen_status|nes_menu_reply:menu|cancelled}]
set_max_delay 5.350 -from $restart1350 -to $menu1350
""")


def arm(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(PRIOR/'arm01'/mode/'link',link)
        src=link/'src'
        if mode=='debug':edit(src/'Makefile',('$(OBJDIR)/main.o : CFLAGS += -flto -Oz','$(OBJDIR)/main.o $(OBJDIR)/rle.o $(OBJDIR)/ymodem.o $(OBJDIR)/smc.o : CFLAGS += -flto -Oz'))
        for name in ('rle','ymodem','smc'):(src/(name+'.c')).touch()
        # Resolve all 62 logical save IDs through one byte per path offset.
        # Names are shared only when the complete image name matches.
        diag=src/'nes_menu_diagnostic.c'
        orig=next(line for line in diag.read_text().splitlines() if line.startswith('static const char boards[]'))
        names=re.findall(r'"(\w+)\\0"',orig)
        assert len(names)==62 and len(set(names))==39
        pool=''.join(k+'\0' for k in dict.fromkeys(names))
        assert len(pool)<=256
        offsets=','.join(str(pool.index(k+'\0')) for k in names)
        edit(diag,(orig,'static const char boards[]="'+pool.replace('\0',r'\000')+'";\nstatic const unsigned char path_offset[62]={'+offsets+'};'),
             ('const char *board=boards;\n    while(index--){while(*board++){}}','const char *board=boards+path_offset[index];'))
        edit(src/'nes_planner211.c',
             ('bool compact1158=false;', '''bool compact1158=false;
 const bool wave=nes_board_id==0xa2 || (unsigned)(nes_board_id-0xb1)<=2;'''),
             ('&&memcmp(&s->maps[g*33]', '&&(wave||memcmp(&s->maps[g*33]'),
             ('*33],66)!=0);','*33],66)!=0));'),
             ('row549_done:', '''row549_done:
 /* The VRC4 collector encodes the verified column translation in
  * raster bits 15..19. Mirror exactly the additional source columns
  * exposed by this scroll, preserving both original edge cells. */
 if(wave){
  unsigned span=0,base=p->hofs[first[g]]>>3;
  for(unsigned y=first[g];y<end[g];y++){
   unsigned dx=(s->raster[y]>>15)&31;
   p->hofs[y]=(p->hofs[y]+8*dx)&511;
   if(dx>span)span=dx;
  }
  for(unsigned x=1;x<=span;x++){
   unsigned c=(base+x)&63,at=((c/32)*1024+row1309*32+c%32)*2;
   uint16_t word;
   memcpy(&word,p->map+at,2);
   map_word185(p,at^2048,word);
  }
 }'''))
        if mode=='debug':
            count=0
            for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
                orig=data=f.read_bytes()
                for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    count+=data.count(prefix+b'1349')
                    data=data.replace(prefix+b'1349',prefix+b'1350')
                if orig!=data:f.write_bytes(data)
            assert count==7
        for f in src.glob('nes_*.c'):f.touch()


if __name__=='__main__':
    for action in sys.argv[2:]:{'board':board,'arm':arm}[action](OUT/sys.argv[1])
