"""Preserve evaluated primary OAM order through the existing 50-bit record."""
from play_cart1137 import *
from prepare_cart1129 import edit

def board():
    copytree(BASE/'m4sv',OUT/'m4sv',dirs_exist_ok=True)
    b=OUT/'paired'
    copytree(BASE/'m4sv',b,dirs_exist_ok=True)
    primary_oam(b)
    registered_cache(b)

def primary_oam(b):
    for file in ('rtl/ppu.sv','rtl/nes.v','nes_probe.sv','nes_live_joint.sv'):
        edit(b/file,('output wire [7:0] native_obj_attribute,native_obj_x','output wire [10:0] native_obj_attribute,output wire [7:0] native_obj_x'))
    edit(b/'rtl/ppu.sv',
         ('module OAMEval(', 'module OAMEval(\noutput reg [5:0] native_owner,'),
         ('wire temp_extra =', '''// The selected Y byte identifies the primary sprite. Read the index
// ahead of pattern fetches. Dummy slots never produce object events.
(* ramstyle="M9K, no_rw_check" *) reg [5:0] owners[0:7];
always @(posedge clk) begin
 if(temp_load && !oam_secondary_ovr && eval_count==0)
   owners[oam_secondary_addr[4:2]]<=oam_addr[7:2];
 // The high plane arrives on dot 264 + 8*n. Hold through that edge.
 if(cycle[2:0]==3'd3) native_owner<=owners[cycle[5:3]];
end
wire temp_extra ='''),
         ('OAMEval spriteeval (','''wire [5:0] native_owner;
wire [7:0] native_attr;
assign native_obj_attribute={native_owner[5:3],native_attr[7:5],native_owner[2:0],native_attr[1:0]};
OAMEval spriteeval (
.native_owner(native_owner),'''),
         ('.native_attribute(native_obj_attribute)', '.native_attribute(native_attr)'))
    edit(b/'nes_native_capture201.sv',('input wire [7:0] obj_attribute,obj_x','input wire [10:0] obj_attribute,input wire [7:0] obj_x'))
    for f in ('nes_native_frame201.sv','nes_native_planes165.sv'):
        edit(b/f,('input wire [7:0] obj_attribute,obj_x','input wire [10:0] obj_attribute,input wire [7:0] obj_x'),
             ('wire [2:0] next_rank','wire [5:0] next_rank'))
    edit(b/'nes_native_planes165.sv',('is_obj?obj_attribute:', 'is_obj?obj_attribute[7:0]:'),
         ("((dot-9'd257)>>3)",'obj_attribute[10:8]'),
         ('assign next_rank=rank;', 'assign next_rank={obj_attribute[10:8],obj_attribute[4:2]};'))
    f=b/'nes_native_compact181.sv'
    s=f.read_text()
    edit(f,('[2:0] next_rank','[5:0] next_rank'),
         (s[s.index(' reg [7:0] rank_valid'):s.index(' wire obj=')],''' reg [63:0] rank_valid;
 (* ramstyle="M9K, no_rw_check" *) reg [6:0] rank_slot[0:63];
 reg [6:0] read_slot;
 always @(posedge clk) read_slot<=rank_slot[next_rank];
'''),
         (s[s.index(' reg forward_object;'):s.index(' wire [7:0] mask=')],''' // Each owner can occur at most once per scanline. The slot read
 // and fragment lookup both settle during the paired pattern fetch.
 wire [5:0] owner={rank,attribute[4:2]};
 wire [38:0] prior_key={object_q[49],object_q[37:0]};
 wire [7:0] prior_mask=object_q[45:38];
 wire same_object=rank_valid[owner] && prior_key==key;
'''),
         (' : rank_slot[next_rank]', ' : read_slot'),('forward_object<=0;',''),
         ('rank_valid[rank]','rank_valid[owner]'),
         ('(forward_object ? forwarded_row : object_q[57:50])','object_q[57:50]'),
         (s[s.index('      // Stable evaluation'):s.index('      if(same_object)objects')],''),
         ('objects[rank_slot[rank]]','objects[read_slot]'),('rank_slot[rank]', 'rank_slot[owner]'),
         (s[s.index('      if(rank==next_rank)'):s.index('       rank_valid[rank]<=1;')],''))

def registered_cache(b):
    # Reuse the registered cache implementation, retaining all 16 tag bits.
    edit(b/'nes_rom_service.sv',
         ('reg [15:0] cpu_line_tag[0:7];reg [7:0] cpu_line_byte[0:7];integer cache_index141;', '''
 (* ramstyle="M9K, no_rw_check" *) reg [23:0] cpu_store[0:7];
 reg [23:0] cpu_lookup;
 always @(negedge clk) cpu_lookup<=cpu_store[cpumem_addr[2:0]];'''),
         (' assign cpu_valid=', ''' always @(posedge clk)
  if(!reset && !fault && response_ok && !pending_ppu)
   cpu_store[pending_address[2:0]]<={pending_address[18:3],rom_data};
 assign cpu_valid='''),
         ('cpu_line_tag[cpumem_addr[2:0]]','cpu_lookup[23:8]'),
         ('cpu_line_byte[cpumem_addr[2:0]]','cpu_lookup[7:0]'),
         ('for(cache_index141=0;cache_index141<8;cache_index141=cache_index141+1)begin cpu_line_tag[cache_index141]<=0;cpu_line_byte[cache_index141]<=0;end',''),
         ('cpu_line_tag[pending_address[2:0]]<=pending_address[18:3];cpu_line_byte[pending_address[2:0]]<=rom_data;',''))


def arm(mode):
    link=OUT/mode/'link'
    copytree(PRIOR/mode/'link',link,dirs_exist_ok=True)
    s=link/'src'
    f=s/'nes_planner211.c'
    old=f.read_text()
    edit(f,('Borrow448','Borrow864'),
         (old[old.index(' memset(rank_used'):old.index('  unsigned tag=nes_obj_tag1023')],''' /* Legacy records use the original eight ranks and zero OAM bits 4:2.
  * Extended records use those three bits for the low primary OAM index.
  * Group stably in dead BG scratch. Reject duplicate owners and a ninth
  * evaluated sprite independently, even when every owner is different. */
 uint8_t *visible=evaluation+224,*head=visible+224,*next=head+64;
 memset(rank_used,0,672);
 memset(head,255,64);
 if(s->counts[2]>128)return fail(p,8);
 for(unsigned i=s->counts[2];i--;){
  uint64_t v=s->objects[i];if(v>>50)return fail(p,8);
  unsigned owner=(((unsigned)(v>>46)&7)<<3)|((unsigned)(v>>32)&7);
  next[i]=head[owner];head[owner]=(uint8_t)i;
 }
 for(unsigned rank=0;rank<64;rank++)for(unsigned i=head[rank];i!=255;i=next[i]){
  uint64_t v=s->objects[i];
'''),
         ('''if(rank_used[y]&(1u<<rank))return fail(p,10);
   rank_used[y]|=(uint8_t)(1u<<rank);''','''if(rank_used[y]==rank+1||++visible[y]>8)return fail(p,10);
   rank_used[y]=(uint8_t)(rank+1);'''))
    for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
        f=s/name
        f.write_bytes(f.read_bytes().replace(b'debug1136',b'debug1137').replace(b'DEBUG1136',b'DEBUG1137').replace(b'edition=1136',b'edition=1137'))
    for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    board()
    for mode in ('debug','release'):arm(mode)
