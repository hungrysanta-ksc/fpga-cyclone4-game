"""Preserve the verified VRC4 ROM and shorten its STOP-to-counter enable."""
from prepare_fire1081_arm import OUT
from prepare_nes_kirby1023 import edit
from quickload_fix1080 import board


def prepare():
    src=OUT.parent/"nes-carts1059/board-21"
    dest=board(src, OUT/"board-21-final2")
    # The phase register is one-hot from reset. Compute exactly the five
    # eligible bits from its existing D inputs and register the reduction.
    # STOP from RUN must keep the already verified ROM count.
    edit(dest,"nes_rom_loader.sv",
         (" wire count_stop=stop", """ (* preserve *) reg clear_count_on_stop;
 always @(posedge mem_clk or posedge reset)begin
  if(reset)clear_count_on_stop<=1;
  else if(active_reset)clear_count_on_stop<=1;
  else clear_count_on_stop<=to_idle || to_ready || to_receive || to_setup || to_release;
 end
 wire count_stop=stop"""),
         ("(phase[IDLE] || phase[READY] || phase[RECEIVE] || phase[SETUP] || phase[RELEASE]);",
          "clear_count_on_stop;"))
    # The endpoint advances check_next only on an earlier ACK or BEGIN; the
    # next READ is a separate 8-byte SPI command. Qualify the claimed address
    # a clock ahead of its request rather than in the PSRAM address enable.
    # Keep the original independent current-address check on the fault path.
    edit(dest, "nes_rom_boot.sv",
         (" assign check_fault=check_failed;", """ reg physical_check_valid;
 always @(posedge mem_clk or posedge reset)
  if(reset)physical_check_valid<=0;else physical_check_valid<=address_valid;
 assign check_fault=check_failed;"""),
         ("check_request && address_valid && !check_failed",
          "check_request && physical_check_valid && !check_failed"))
    return dest


if __name__=="__main__":
    prepare()
