// SPDX-License-Identifier: MIT
// Stream both 512-byte map tails, in order, from the owned old/new bank pair.
// A missing sample stalls admission. Loss of ownership requires a new start.
module nes_map_tail1181(
    input wire clk, reset, stop, owned, start, sample,
    input wire [15:0] previous_word, current_word,
    output reg busy, done, equal,
    output reg [8:0] index
);
    always @(posedge clk) begin
        if (reset || stop || !owned) begin
            busy <= 0;
            done <= 0;
            equal <= 0;
            index <= 0;
        end else if (start && !busy) begin
            busy <= 1;
            done <= 0;
            equal <= 1;
            index <= 0;
        end else if (busy && sample) begin
            equal <= equal && previous_word == current_word;
            if (&index) begin
                busy <= 0;
                done <= 1;
            end else index <= index + 1'b1;
        end
    end
endmodule
