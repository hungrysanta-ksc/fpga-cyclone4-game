"""One Namco 163 image with two PRG/CHR geometries selected by checked BEGIN."""
from shutil import copytree
from probe_namco1099 import OUT,ROOT
from prepare_jump1098 import OLD,edit

BOARD=OUT/"n163"
def board():
    copytree(OLD/"ex5",BOARD,dirs_exist_ok=True)
    def patch(name,*pairs):edit(BOARD/name,*pairs)
    f=BOARD/"cart_nrom.sv"
    head=f.read_text().split("wire [7:0] mapper_byte;")[0].replace("input wire restore_bank","input wire half_size,restore_bank")
    f.write_text(head+(ROOT/"rtl/nes_namco1099.svh").read_text())
    patch("board.qsf",("set_global_assignment -name SYSTEMVERILOG_FILE nes_exrom_voyage1073.sv",""))
    (BOARD/"nes_exrom_voyage1073.sv").unlink()
    patch("nes_rom_spi.sv",("8'h8c,flags","8'h92,flags"),
          ("wire slot_stop=pending_arg[0] && raw_run && raw_loaded && !boot_fault;", """// Decode at captured, alongside pending and the sampled RUN/loaded bits.
 // A fault on the retirement edge must still cancel retention immediately.
 reg keep_image, earn_image;
 always @(posedge mem_clk or posedge reset)
  if(reset)begin keep_image<=0;earn_image<=0;end
  else begin
   keep_image<=!captured || (pending_command>1 && pending_command!=6 &&
    (pending_command!=4 || (pending_arg[0] && run_enable && loaded)));
   earn_image<=captured && (pending_command==9 || (pending_command==2 && load_chr32));
  end"""),
          ("wire image_write=pending && (pending_command==0 || pending_command==1);",""),
          ("(verified && !image_write && (!command_stop || slot_stop) && !command_begin) || command_finish || (pending && pending_command==2 && load_chr32)",
           "(verified && keep_image && (!command_stop || !boot_fault)) || earn_image"),
          ("output reg load_begin,load_chr32,","output reg short_prg,load_begin,load_chr32,"),
          ("load_chr32<=0;","load_chr32<=0;short_prg<=0;"),
          ("load_chr32<=pending_arg[0];","begin load_chr32<=pending_arg[0];short_prg<=pending_arg[2];end"),
          ("arg!=2 && arg!=3","(arg&8'hfa)!=2"),
          ("check_response_address[19:9]==check_request_tag[19:9]","check_response_address[20:9]==check_request_tag[20:9]"))
    patch("nes_spi_boot.sv",("wire load_begin,load_chr32,","wire short_prg,load_begin,load_chr32,"),
          (".load_chr32(load_chr32),",".short_prg(short_prg),.load_chr32(load_chr32),"))
    patch("nes_rom_boot.sv",("load_begin,load_chr32,","load_begin,short_prg,load_chr32,"),
          (".load_chr32(load_chr32)",".short_prg(short_prg),.load_chr32(load_chr32)"),
          ("check_address < 21'h140000","check_address < (short_prg ? 21'h40000 : 21'h80000)"),
          ("{check_address[20],1'b0,check_address[19:0]}","{short_prg ? check_address[17] : check_address[18],3'd0,!short_prg && check_address[17],check_address[16:0]}"),
          ("{raw_check_address[21],raw_check_address[19:0]}","{|raw_check_address[20:18] || (short_prg && raw_check_address[17]),1'b0,!short_prg && raw_check_address[21],short_prg ? raw_check_address[21] : raw_check_address[17],raw_check_address[16:0]}"))
    patch("nes_rom_loader.sv",("load_begin,load_chr32,","load_begin,short_prg,load_chr32,"),
          ("// State-only legality","(* keep *) wire busy_next=to_receive || to_run || to_setup || to_write || to_hold || to_release;\n // State-only legality"),
          ("<=to_receive || to_run || to_setup || to_write || to_hold || to_release;","<=busy_next;"),
          ("<=to_idle || to_receive || to_run || to_setup || to_write || to_hold || to_release;","<=to_idle || busy_next;"),
          ("total=21'h140000;","total=short_prg ? 21'h40000 : 21'h80000;\n wire pattern=short_prg ? loaded_bytes[17] : loaded_bytes[18];"),
          ("{loaded_bytes[20],1'b0,loaded_bytes[19:0]}","{pattern,3'd0,!short_prg && loaded_bytes[17],loaded_bytes[16:0]}"),
          ("loaded_bytes[20]?byte_address","pattern?byte_address"),
          ("loaded_bytes[20:8]==13'h13ff","loaded_bytes[20:8]==(short_prg ? 13'h3ff : 13'h7ff)"))
    patch("nes_source_epoch207.sv",("loaded_bytes!=21'h140000","(loaded_bytes!=21'h40000 && loaded_bytes!=21'h80000)"))
    # Match cdc576 single_bit_first. Only the asynchronous first flop is
    # bounded here. The second stage and all mapper users remain timed.
    with (BOARD/"board.sdc").open("a") as sdc:
        path=" -from [cdc181_exact {nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_boot:boot|nes_rom_loader:loader|loaded_bytes[18]}] -to [cdc181_exact {nes_live_joint:core|size_sync[0]}]\n"
        sdc.write("\nset_max_delay 11.904"+path+"set_false_path -hold"+path)
    patch("nes_checkpoint_memory.sv",("state_address[24:13]==12'h1e1","1'b0"),
          ("cpumem_addr[24:13]==12'h1e1","1'b0"))
    patch("nes_live_joint.sv",("nes_probe dut(.*);","""// The length remains constant throughout RUN and has settled before memory clear ends.
 (* altera_attribute="-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) reg [1:0] size_sync;
 always @(posedge clk)size_sync<={size_sync[0],loaded_bytes[18]};
 wire half_size=size_sync[1];
 nes_probe dut(.*);"""))
    patch("nes_probe.sv",("input wire cart_ppu_ready,","input wire half_size,cart_ppu_ready,"),
          (".cart_ppu_ready(cart_ppu_ready)",".half_size(half_size),.cart_ppu_ready(cart_ppu_ready)"),
          (".ext_audio('0)",".ext_audio(1'b1)"))
    patch("rtl/nes.v",("input wire cart_ppu_ready,","input wire half_size,cart_ppu_ready,"),
          ("cart_top multi_mapper (","cart_top multi_mapper (.half_size(half_size),"),
          ("prg_addr==16'h5105","prg_addr[15:13]==3'b110"),
          ("sprite_preview699 && !cycle[0];","!cycle[0];"))
    patch("nes_checkpoint_spi.sv",("WORDS=2785","WORDS=1649"))
    patch("rtl/savestates.vhd",("65,97,98,1122,1378,1634","65,97,unused,113,369,625"),
          ("224,1248,1504,1760,2784","112,112,368,624,1648"),("000015C2","00000CE2"),
          ("to_unsigned(225,10)","to_unsigned(113,10)"),
          ("(word_index>=33 and word_index<=35)","mapper_word"),
          ("if last_region_byte then region <= region+1; end if;","if last_region_byte then if region=1 then region <= 3; else region <= region+1; end if; end if;"))
if __name__=="__main__":board()
