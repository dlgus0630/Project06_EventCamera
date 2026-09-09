`timescale 1ns / 1ps

module input_buf(
    input clk, reset_p,
    input start,
    input [7:0] pixel,
    output reg [7:0] value00, value01, value02, value03, value04,
                     value05, value06, value07, value08, value09,
    output reg [9:0] buf_idx,
    output reg valid_buf);

    localparam WIDTH = 30;
    localparam HIGHT = 30;

    localparam IDLE             = 0;
    localparam BUFFER_LOAD      = 1;
    localparam OUT_FILTER_FRAME = 2;

    reg [1:0] state, next_state;
    always @(negedge clk, posedge reset_p) begin
        if (reset_p) state <= IDLE;
        else state = next_state;
    end

    reg [7:0] buffer[0:HIGHT-1][0:WIDTH-1];
    reg [4:0] w_idx, h_idx;

    always @(posedge clk, posedge reset_p) begin
        if (reset_p) begin
            w_idx <= 0;
            h_idx <= 0;
            next_state = IDLE;
            buf_idx = 0;
            value00 = 0;
            value01 = 0;
            value02 = 0;
            value03 = 0;
            value04 = 0;
            value05 = 0;
            value06 = 0;
            value07 = 0;
            value08 = 0;
            value09 = 0;
        end 
        else begin
            case (state)
                IDLE: begin
                    if (start) next_state = BUFFER_LOAD;
                    else next_state = IDLE;
                end
                BUFFER_LOAD: begin
                    if(h_idx == 0 || h_idx == 29 || w_idx == 0 || w_idx == 29)buffer[h_idx][w_idx] = 0;
                    else begin
                        buffer[h_idx][w_idx] = pixel;
                        buf_idx = buf_idx + 1;
                    end
                    w_idx = w_idx + 1;
                    if(w_idx == 30)begin
                        w_idx = 0;
                        h_idx = h_idx + 1;
                    end
                    w_idx = w_idx + 1;
                    if(h_idx == 30)begin
                        w_idx = 0;
                        h_idx = h_idx + 1;
                        if(h_idx == 30)begin
                            h_idx = 0;
                            buf_idx = 0;
                            next_state = OUT_FILTER_FRAME;
                        end
                    end
                end
                OUT_FILTER_FRAME: begin
                    if(w_idx >= 28)begin
                        w_idx = 0;
                        if(h_idx >= 28)begin
                            h_idx = 0;
                            next_state = IDLE;
                            valid_buf = 0;
                        end
                        else h_idx = h_idx + 1;
                    end
                    valid_buf = 1;
                    value00 = buffer[h_idx][w_idx];
                    value01 = buffer[h_idx][w_idx+1];
                    value02 = buffer[h_idx][w_idx+2];
                    value03 = buffer[h_idx+1][w_idx];
                    value04 = buffer[h_idx+1][w_idx+1];
                    value05 = buffer[h_idx+1][w_idx+2];
                    value06 = buffer[h_idx+2][w_idx];
                    value07 = buffer[h_idx+2][w_idx+1];
                    value08 = buffer[h_idx+2][w_idx+2];
                    w_idx = w_idx + 1;
                end 
            endcase
        end
    end

endmodule

module conv2d(
    input clk, reset_p,
    input valid_buf,
    input [7:0] value00, value01, value02, value03, value04,
                value05, value06, value07, value08, value09,
    output reg signed [15:0] conv_out_0, conv_out_1, conv_out_2, conv_out_3, conv_out_4,
    output reg valid_out_calc);

    localparam ROW = 3;
    localparam COLUMN = 3;

    reg [7:0] buffer [0:COLUMN-1][0:ROW-1];
    reg signed [7:0] weight_0 [0:8];
    reg signed [7:0] weight_1 [0:8];
    reg signed [7:0] weight_2 [0:8];
    reg signed [7:0] weight_3 [0:8];
    reg signed [7:0] weight_4 [0:8];
    reg signed [7:0] bias     [0:4];

    initial begin
        $readmemh("conv2d0.txt", weight_0);
        $readmemh("conv2d1.txt", weight_1);
        $readmemh("conv2d2.txt", weight_2);
        $readmemh("conv2d3.txt", weight_3);
        $readmemh("conv2d4.txt", weight_4);
        $readmemh("conv2d_bias.txt", bias);    
    end

    always @(posedge clk, posedge reset_p) begin
        if(reset_p) begin
            conv_out_0 = 0;
            conv_out_1 = 0;
            conv_out_2 = 0;
            conv_out_3 = 0;
            conv_out_4 = 0;
            valid_out_calc = 0;
        end
        else if(valid_buf) begin
            valid_out_calc = 1;
            conv_out_0 = value00 * weight_0[0] +
                         value01 * weight_0[1] + 
                         value02 * weight_0[2] +
                         value03 * weight_0[3] + 
                         value04 * weight_0[4] + 
                         value05 * weight_0[5] +
                         value06 * weight_0[6] + 
                         value07 * weight_0[7] + 
                         value08 * weight_0[8] +
                         bias[0];
            if(conv_out_0 < 0)conv_out_0 = 0;
            conv_out_1 = value00 * weight_1[0] +
                         value01 * weight_1[1] + 
                         value02 * weight_1[2] +
                         value03 * weight_1[3] + 
                         value04 * weight_1[4] + 
                         value05 * weight_1[5] +
                         value06 * weight_1[6] + 
                         value07 * weight_1[7] + 
                         value08 * weight_1[8] +
                         bias[1];
            if(conv_out_1 < 0)conv_out_1 = 0;
            conv_out_2 = value00 * weight_2[0] +
                         value01 * weight_2[1] + 
                         value02 * weight_2[2] +
                         value03 * weight_2[3] + 
                         value04 * weight_2[4] + 
                         value05 * weight_2[5] +
                         value06 * weight_2[6] + 
                         value07 * weight_2[7] + 
                         value08 * weight_2[8] +
                         bias[2];
            if(conv_out_2 < 0)conv_out_2 = 0;
            conv_out_3 = value00 * weight_3[0] +
                         value01 * weight_3[1] + 
                         value02 * weight_3[2] +
                         value03 * weight_3[3] + 
                         value04 * weight_3[4] + 
                         value05 * weight_3[5] +
                         value06 * weight_3[6] + 
                         value07 * weight_3[7] + 
                         value08 * weight_3[8] +
                         bias[3];
            if(conv_out_3 < 0)conv_out_3 = 0;
            conv_out_4 = value00 * weight_4[0] +
                         value01 * weight_4[1] + 
                         value02 * weight_4[2] +
                         value03 * weight_4[3] + 
                         value04 * weight_4[4] + 
                         value05 * weight_4[5] +
                         value06 * weight_4[6] + 
                         value07 * weight_4[7] + 
                         value08 * weight_4[8] +
                         bias[4];
            if(conv_out_4 < 0)conv_out_4 = 0;
        end
        else valid_out_calc = 0;
    end

endmodule
