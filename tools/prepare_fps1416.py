# SPDX-License-Identifier: MIT
"""Export verified backdrop frames while CHR is being rewritten."""
import shutil, sys
from prepare_fps1415 import OUT as LAST, ARM as BASE, FINAL as OLD, NAME, TREE, REPO
from prepare_fps1414 import edit

OUT=LAST.parent/'nes-window1416'
CANDIDATE=OUT/'backdrop'
RTL=OUT/'admit'
ARM=OUT/'credit'
DIAG=OUT/'final'
SPLIT=OUT/'sync'
FINAL=OUT/'monitor'

def backdrop(folder):
    dst=folder/TREE
    shutil.copytree(OLD/TREE,dst)
    # No fetches, patch or exception is allowed to depend on a stale mirror.
    # Do not change the reader interlock. The compact collector proves every
    # unpatched, group-free row is empty and the raster checks its backdrop.
    edit(dst/'nes_native_frame201.sv',
         (' assign group_count=(real_groups==0', ''' wire no_pattern_rows=(real_groups==0 && object_count==0 &&
                         exception_count==0 && patch_count==0);
 assign group_count=(real_groups==0'''),
         ('geometry_valid<=!snapshot_conflict && patch_generation',
          'geometry_valid<=(!snapshot_conflict || no_pattern_rows) && patch_generation'))
    # A dirty, unreadable mirror never certifies retained CHR slots.
    edit(dst/'nes_live_joint.sv',
         ('.fine_receipt(fine_receipt),.clean_pages(clean_pages),.chr_unchanged(chr_unchanged), .patch_count(',
          '''.fine_receipt(fine_receipt && !snapshot_conflict),
 .clean_pages(snapshot_conflict ? 8'd0 : clean_pages),
 .chr_unchanged(chr_unchanged && !snapshot_conflict), .patch_count('''))

def admit():
    # The original high-bit check fed the enables of every PSRAM address
    # pin. Stage exactly one validated loader read before the physical port.
    dst=RTL/TREE
    shutil.copytree(CANDIDATE/TREE,dst)
    edit(dst/'nes_rom_boot.sv',
         (''' wire [21:0] physical_check_address=check_address[19] ?
     {1'b1,2'b0,check_address[18:0]} : {2'b0,check_address};''',
          ''' // AXD accepts at most 512 KiB. Valid check addresses are PRG.
 reg [18:0] checked_addr;
 reg pending_check;
 always @(posedge mem_clk or posedge reset)
  if(reset)pending_check<=0;
  else pending_check<=check_request && check_ready && address_valid;
 always @(posedge mem_clk)
  if(check_request)checked_addr<=check_address[18:0];'''),
         ('assign check_ready=check_active && raw_check_ready;', 'assign check_ready=check_active && raw_check_ready && !pending_check;'),
         ('!check_enable || !raw_check_ready || !address_valid','!check_enable || pending_check || !raw_check_ready || !address_valid'),
         ('.check_request(check_request && address_valid && !check_failed)', '.check_request(pending_check && check_active)'),
         ('.check_address(layout(physical_check_address))', ".check_address({3'b0,checked_addr})"))

def final():
    dst=DIAG/TREE
    shutil.copytree(RTL/TREE,dst)
    # Recombine the two synchronised levels only at the diagnostic taps.
    # Bus drivers and their asynchronous core reset gate stay untouched.
    edit(dst/'fxpak_nes_screen137_top.sv',
         ('.bus_drive(consumer_dir&&!consumer_oe)', '.drive_reset(core_reset),.bus_drive((sink_oe204!=bus_oe_n)&&(sink_oe204?bus_dir:sink_dir204))'))
    edit(dst/'nes_screen_status151.sv',
         ('input wire bus_drive,','input wire drive_reset,bus_drive,'),
         ('active_sync,drive_sync;',"""active_sync;
 (* preserve *) reg [1:0] drive_sync,disable_sync;
 wire observed_drive=drive_sync[1]&&!disable_sync[1];"""),
         ('drive_sync<=0;', 'drive_sync<=0;disable_sync<=3;'),
         ('drive_sync<={drive_sync[0],bus_drive};','drive_sync<={drive_sync[0],bus_drive};disable_sync<={disable_sync[0],drive_reset};'),
         ('if(drive_sync[1] && vector_match)', 'if(observed_drive && vector_match)'),
         ('if(drive_sync[1] && !vector_match)', 'if(observed_drive && !vector_match)'),
         ('observed_read && drive_sync[1]', 'observed_read && observed_drive'),
         ('status_error,drive_sync[1]', 'status_error,observed_drive'))

def sync(folder):
    dst=folder/TREE
    shutil.copytree(DIAG/TREE,dst)
    # Same asynchronous reset monitor and same host-clock bound. The original
    # drive path still depends on reset through bus enable. Bound both
    # first-stage inputs in the selected monitor.
    for name in ('cdc576.sdc','initial576.sdc'):
        path=dst/name
        lines=path.read_bytes().splitlines(keepends=True)
        keys=[i for i,r in enumerate(lines) if b'core_release|release_reset[1]' in r and b'|drive_sync[0]' in r]
        assert len(keys)==2 and b'set_max_delay 11.904' in lines[keys[0]] and b'-hold' in lines[keys[1]]
        for i in keys:
            new=lines[i].replace(b'|drive_sync[0]',b'|disable_sync[0]')
            lines[i]=lines[i]+new if folder==FINAL else new
        path.write_bytes(b''.join(lines))

def firmware(folder):
    for mode in ('debug','release'):
        dst=folder/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        s=dst/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                data=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(key+b'1415',key+b'1416')
                assert data!=f.read_bytes()
                f.write_bytes(data)
        if folder.name=='credit':
            edit(s/'nes_native_runtime165.c',
                 ('At the original 17-block cutoff','For warm pattern RAM, at 7 blocks, otherwise at 17'),
                 ('s->prefetch_left<=23 && (s->prefetch_left&1)', 's->prefetch_left<=(s->plan.bank_history==1?33:23) && (s->prefetch_left&1)'))
        if folder.name=='pace':
            edit(s/'nes_native_sink165.c',
                 ('(section==5 || nes_board_id==0xa7 || !data)', '(section==5 || section==3 || nes_board_id==0xa7 || !data)'))
        if folder.name in ('flow','warm'):
            edit(s/'nes_plan_service200.c',
                 ('if(bg675(p) && (nes_board_id!=0x95', """/* Warm pattern-RAM updates with a known zero and four BG tiles:
     * let the producer run while the CPU evaluates remaining objects. */
  if(!p->sent && p->bank_history==1 && p->count==5 && !p->sink->map_next)return flush(p);
  if(bg675(p) && (nes_board_id!=0x95"""))
        if folder.name in ('tail','warm'):
            edit(s/'nes_native_sink165.c',
                 ('if((s->plan && s->plan->sent>2) || different1393(b+112,b+116,396))',
                  """unsigned head=different1393(b+112,b+116,396)?208:112;
 if((s->plan && s->plan->sent>2) || (head==208 && different1393(b+208,b+212,300)))"""),
                 ('packet(s,2,4,0,b,112)&&packet_wire(s,8,4,112,b+112,4,400)',
                  'packet(s,2,4,0,b,head)&&packet_wire(s,8,4,head,b+head,4,512-head)'))
        for f in s.glob('nes_*.c'): f.touch()

if __name__=='__main__':
    for name in sys.argv[1:]:
        if name=='backdrop': backdrop(CANDIDATE)
        elif name=='admit':admit()
        elif name=='final':final()
        elif name=='sync':sync(SPLIT)
        elif name=='monitor':sync(FINAL)
        else:
            assert name in ('warm','control','flow','tail','pace','credit')
            firmware(OUT/name)
