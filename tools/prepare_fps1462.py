# SPDX-License-Identifier: MIT
"""Port early snapshot release without changing the display retirement."""
from prepare_fps1461 import OUT as BASE,IMAGES,edit
from rtl_cart1459 import mother,goemon
from rtl_cart1460 import board as x5u
from shutil import copytree
import sys

OUT=BASE.parent/'nes-window1462'
ARM=OUT/'trial'
SOURCES={p.name:p/'board' for p in IMAGES.iterdir()}|dict(ms=BASE/'fit/inputs',v4c=goemon,x5u=x5u)
SOURCES['191']=mother
SINGLE='sxu tb b153 chrram chrram-debug m5f cool fk m5d m5j m5w n19r'.split()

MIXED=['191','sh2u']
EXTRA=MIXED+['ex5r','jbk']
TARGETS=SINGLE+EXTRA

def prepare(key):
    assert key in TARGETS
    src=SOURCES[key]
    path=OUT/key/'board'
    def require(module,*checks):
        text=(src/(module+'.sv')).read_text()
        for s in checks:assert s in text,(key,module,s)
    require('nes_live_joint','.can_start(snapshot_ready)',
        '.start_permitted(export_permitted204||reader_drained204)',
        '.ack_accept(native_ack_data[16]&&export_permitted204)')
    require('nes_capture_lease201','assign retire_permitted=valid_source&&reader_drained;',
            'if(retire_commit&&!bad_retire)waiting_display<=0;')
    require('nes_plan_batch206','if(closed||retire_valid)nf<=1;', 'RUN:if(tile_done)',
            'ENDING:if(end_valid&&end_ready)begin state<=WAIT;closed<=1;',
            'assign plan_closed=closed&&!nc;', 'assign end_generation=plan_generation;')
    require('nes_direct206','assign retire_generation=eg;', '.end_generation(eg)')
    require('nes_source_tile192','assign drained=chr_idle')
    if key=='jbk':
        require('nes_chr_snapshot','assign held=capture_owned || display_owned;',
                'assign can_start=!reset && !capture_owned && stable;','assign idle=!response;')
        copytree(src,path)
        edit(path/'nes_live_joint.sv',('.display_owned(display_owned),.display_gen(captured_gen204)',
             '.display_owned(display_owned && !(plan_closed204 && retire_permitted204)),.display_gen(captured_gen204)'))
        return
    tag='generation' if key=='ex5r' else 'start_gen'
    require('nes_live_joint',f".{tag}(native_generation+16'd1),.retire_gen(retire_gen204)")
    if key in MIXED:require('nes_chr_snapshot','held && retire && retire_gen==owner')
    elif key=='ex5r':require('nes_chr_snapshot','held && release_owner','retire && owner==retire_gen')
    else:require('nes_chr_snapshot','discard || (retire && retire_gen==owner)')
    copytree(src,path)
    edit(path/'nes_live_joint.sv',('.retire(retire_commit204 && retire_permitted204),.'+tag+'(',
        '''// The fenced snapshot can be reused once its last reader drains.
 // The display lease and next COMMIT still wait for EA.
 .retire(plan_closed204 && retire_permitted204),.''' +tag+'('))
    if key not in SINGLE:return
    edit(path/'nes_chr_snapshot.sv',
         ('discard || (retire && retire_gen==owner)','discard || (held && retire && retire_gen==owner)',
          2 if key in ('sxu','tb') else 1))

def registered_check(key):
    # Use the tag already latched by command 7 before its validated
    # request pulse. Keep the transaction sequencer and response checks.
    src=OUT/key/'board'
    dst=OUT/key/'check'
    copytree(src,dst)
    f=dst/'nes_rom_spi.sv'
    assert "if(pending && pending_command==4'h7)check_request_tag<=check_next;" in f.read_text()
    edit(f,('assign check_address=check_next;', '''// Only sampled on check_request, after the command tag has latched.
 assign check_address=check_request_tag;'''))

def compact(key):
    from compact1458 import apply
    dst=OUT/key/'compact'
    copytree(OUT/key/'board',dst)
    apply(dst)
    if (IMAGES/key/'client/sink-program.hex').exists():
        (dst/'sink-program.hex').write_bytes((IMAGES/key/'client/sink-program.hex').read_bytes())
    if (IMAGES/key/'compact').exists():
        assert (dst/'nes_checkpoint_spi.sv').read_bytes()==(IMAGES/key/'compact/nes_checkpoint_spi.sv').read_bytes()

def guard(key):
    assert key in ('sh2u','chrram-debug','m5j')
    dst=OUT/key/'guard'
    copytree(OUT/key/('compact' if key=='chrram-debug' else 'board'),dst)
    p=dst/'nes_diag_startup_guard.sv'
    s=p.read_text()
    assert 'WAIT_CYCLES-1' in s
    p.write_text(s[:s.index(' reg [WIDTH-1:0] elapsed')] + ''' // Bias once on the arming edge. The carry replaces the terminal comparator.
 localparam [WIDTH:0] START=(1<<WIDTH)-WAIT_CYCLES;
 reg [WIDTH:0] elapsed=0;
 reg armed=0;
 assign ready=!reset && elapsed[WIDTH];
 always @(posedge clk or posedge reset)begin
  if(reset)begin elapsed<=0;armed<=0;end
  else if(!armed)begin elapsed<=START;armed<=1;end
  else if(!elapsed[WIDTH])elapsed<=elapsed+1'b1;
 end
endmodule
''',newline='\n')
    if key!='chrram-debug':return
    p=dst/'nes_chr_snapshot.sv'
    s=p.read_text().replace('modified,after_capture;', 'modified;')
    assert '&& !dirty && !changed;' in s
    p.write_text(s[:s.index('  if(reset)begin modified')] + '''  // can_start excludes simultaneous writes. On discard trust no page.
  if(reset || discard)begin modified<=8'hff;clean_pages<=0;fine_receipt<=0;end
  else if(start && can_start)begin
   clean_pages<=narrow?{1'b0,pair_seen,group_id[5:1],group_id[0] && !pair_seen}:~modified;
   fine_receipt<=narrow;modified<=0;
  end else modified<=modified|write_mask;
 end
''' + s[s.index(' reg [12:0] bus_addr;'):],newline='\n')

def arm():
    # Keep the 1461 clock whitelist. Only the debug ID changes.
    for mode in ('debug','release'):
        link=ARM/mode/'link'
        copytree(BASE/'trial'/mode/'link',link)
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(link/'src'/n,('1461','1462',c))
            for p in (link/'src').glob('nes_*.c'):p.touch()

if __name__=='__main__':
    for key in sys.argv[1:]:
        if key=="arm":arm()
        elif key.startswith('guard-'):guard(key[6:])
        elif key.startswith("check-"):registered_check(key[6:])
        elif key.startswith('small-'):compact(key[6:])
        else:prepare(key)
