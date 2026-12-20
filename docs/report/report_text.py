# The text of the report. Edit the words here, or directly in the .docx.
def write_report(r, heads):
    d = r.d
    # ------------------------------------------------------------ title page
    for _ in range(4): d.add_paragraph()
    t = d.add_paragraph("Systolic-Array Accelerator for Neural Network Inference", style="Title"); t.alignment = AL.CENTER
    for txt, size in (("A 4\u00d74 design in Python and SystemVerilog", 14), ("", 12),
                      ("CS-339 Computer Architecture", 14), ("Project Report", 14), ("", 12), ("", 12),
                      ("**Submitted by**", 12), ("Zainab Saeed  (CMS ID 509170)", 12), ("Maryam Ubaid  (CMS ID 511128)", 12), ("BSCS-14D, 5th Semester", 12), ("", 12),
                      ("**Submitted to**", 12), ("Maryam Riaz", 12), ("Department of Computing", 12), ("School of Electrical Engineering and Computer Science", 12), ("National University of Sciences and Technology (NUST)", 12), ("", 12),
                      ("[[submission date]]", 12)):
        p = d.add_paragraph(); p.alignment = AL.CENTER
        r.runs(p, txt, size=size)
    r.toc(heads or [(1, "x")])

    # ------------------------------------------------------------ abstract
    r.h1("Abstract")
    r.p("Matrix multiplication is the main calculation inside neural networks, and it is made of a very large number of multiply-accumulate (MAC) steps. A processor that does one step at a time is slow. This project designs a 4\u00d74 weight-stationary systolic array: a grid of 16 small processing elements that work at the same time and pass data to their neighbours. A hardware controller cuts larger matrices into 4\u00d74 tiles, so the same small array can multiply matrices of any size that fits in its memories.",
        "The design was built twice: as a cycle-accurate model in Python and as hardware in SystemVerilog. It was improved in two steps. Pipelining lets a new input row enter in every clock cycle. Double-buffered weights let the next tile follow the previous one with no waiting. On a 64\u00d764 by 64\u00d764 multiplication, the final design needs 16,391 cycles against 262,144 for one MAC per cycle. This is a speed-up of 15.99 times, where 16 is the limit. On a 10\u00d7784 by 784\u00d71 multiplication it needs 1,967 cycles, against 9,408 for our original version.",
        "As an application, a small neural network that recognises handwritten digits was run on the array. It classified 350 of 360 test images correctly (97.22%). Every score was identical to the one from a plain sequential program, and the matrix multiplications needed 15.58 times fewer cycles.",
        "Both versions were checked by self-checking tests, which also caught all six bugs that we planted in the design and its tests. Synthesis with Yosys shows that the improved array uses only 3.3% more cells than the original one. All results come from simulation and generic-gate synthesis, so the report gives no clock speed, power or chip area.")

    # ------------------------------------------------------------ 1
    r.h1("1. Introduction")
    r.h2("1.1 The problem")
    r.p("If A has M rows and K columns, and W has K rows and N columns, then the product C = A \u00d7 W has M rows and N columns. Each value of C is:")
    r.eq("C[m][n] = A[m][0]\u00b7W[0][n] + A[m][1]\u00b7W[1][n] + \u2026 + A[m][K\u22121]\u00b7W[K\u22121][n]")
    r.p("One multiplication followed by one addition is called a **multiply-accumulate**, or MAC. The whole product needs M \u00d7 K \u00d7 N of them. Two 64\u00d764 matrices therefore take 262,144 MACs, which is 262,144 cycles for a machine with a single multiplier.",
        "This matters because neural networks spend most of their calculation on matrix multiplication. In one layer, A holds the input values, W holds the trained weights and C holds the results. The MACs for different values of C do not depend on each other, so many of them can be done at the same time. The difficulty is to deliver the right numbers to many multipliers in every cycle.")
    r.h2("1.2 Our solution")
    r.p("A systolic array solves this by connecting simple processing elements (PEs) in a grid. Each PE does one MAC per cycle and then hands its data to the next PE. A value is read from memory once and is then reused by a whole row of PEs. With 16 PEs, a 4\u00d74 array can do at most 16 MACs per cycle, so the best possible speed-up over a single multiplier is 16 times.")
    r.h2("1.3 Objectives")
    r.bullets("Design a 4\u00d74 systolic array and describe it in SystemVerilog.",
              "Build a Python model that gives the same results and the same cycle counts, so that the two can be compared.",
              "Support matrices larger than 4\u00d74 by cutting them into tiles.",
              "Run a handwritten-digit classifier on the array, and show that it gives exactly the same answers as a sequential program.",
              "Keep the PEs as busy as possible, and measure this with cycle counts, speed-up and utilisation.",
              "Verify the design with tests that check themselves.",
              "Measure the size of the circuit with an open-source synthesis tool.")
    r.h2("1.4 Scope")
    r.p("The project covers design, simulation and synthesis to generic logic gates. Running the design on an FPGA or making a chip was outside the scope. Numbers are 32-bit signed integers.")

    # ------------------------------------------------------------ 2
    r.h1("2. Background")
    r.h2("2.1 Systolic arrays")
    r.p("The systolic array was introduced by H. T. Kung and Charles Leiserson at Carnegie Mellon University in the late 1970s. They describe a systolic system as a network of processors that compute and pass data through the system in a regular rhythm [1]. The name comes from *systole*, the beat of the heart: data is pumped through the processors as blood is pumped through the body. Kung's later article explained the idea as a general way to turn a calculation into hardware [2].",
        "Two properties make the idea attractive for hardware [1]:")
    r.bullets("**Regular structure.** Almost all the processors are identical, so one small design is repeated many times.",
              "**Short, simple connections.** Each processor talks only to its neighbours.")
    r.p("There is also a third benefit. Because a value is passed from one processor to the next, it is used many times after a single memory read. Reading a large memory costs much more power than arithmetic, and this is the reason Google gives for using systolic execution in its TPU [3].")
    r.h2("2.2 What stays still: the dataflow")
    r.p("Each MAC needs an input, a weight and a partial sum. A design can keep one of these in place inside the PE and move the others. This choice is called the dataflow. Chen, Emer and Sze compare several dataflows for neural network hardware [4]. Table 1 shows two common ones.")
    r.table("Two common dataflows, following the classification in [4].", [3.2, 4.2, 8], [
        ["Dataflow", "Stays in the PE", "Main aim"],
        ["Weight stationary", "The weight", "Read each weight rarely and reuse it many times"],
        ["Output stationary", "The partial sum", "Avoid moving and storing partial sums"]], num_from=9)
    r.p("Our array is **weight stationary**. This suits neural networks, because the same weights are used for every row of input. Once a tile of weights is loaded, any number of input rows can be streamed through it.")
    r.h2("2.3 The Google TPU")
    r.p("The best-known systolic array is in Google's first Tensor Processing Unit (TPU), described in a 2017 paper [3]. Its matrix unit has 256\u00d7256 = 65,536 MAC units that work on 8-bit integers. It runs at 700 MHz and reaches a peak of 92 trillion operations per second. The paper reports that the chip was on average about 15 to 30 times faster than the CPU and GPU of the same period on Google's own workloads.",
        "Our design is far smaller, but it uses the same main ideas. In the TPU, inputs enter from the left and the calculation moves through the grid as a diagonal wave. The weights are loaded in advance, and the new weights take effect together with the first data of a new block. The unit stores one tile of weights in use and a second one waiting, which hides the 256 cycles needed to shift a tile in [3]. This second tile is the double buffering that we use in Chapter 3. Table 2 compares the two designs.")
    r.table("The first Google TPU [3] and this project.", [4.6, 5.4, 5.8], [
        ["Feature", "Google TPU (first version)", "This project"],
        ["Array size", "256\u00d7256 (65,536 MACs)", "4\u00d74 (16 MACs)"],
        ["Input and weight size", "8-bit integers", "32-bit signed integers"],
        ["Partial sums", "Collected in 32-bit accumulators", "32-bit signed integers"],
        ["Weight buffering", "Two tiles (double-buffered)", "Two tiles (double-buffered)"],
        ["Loading a weight tile", "256 cycles, shifted in", "1 cycle, all 16 in parallel"],
        ["Clock speed", "700 MHz", "Not known (simulation only)"]], num_from=9)
    r.h2("2.4 Terms used in this report")
    r.table("Short definitions.", [3.4, 12.4], [
        ["Term", "Meaning"],
        ["PE", "Processing element: one multiplier, one adder and a few registers"],
        ["Partial sum", "A result that is still being added up as it moves down a column"],
        ["Pipelining", "Starting new work before the earlier work has finished"],
        ["Latency", "Cycles between a row going in and its result coming out"],
        ["Tile", "A 4\u00d74 piece of the weight matrix"],
        ["Bubble", "A cycle in which no valid row is sent in"],
        ["Utilisation", "The share of the available PE cycles that did useful MACs"],
        ["RTL", "Register-transfer level: the SystemVerilog description of the hardware"]], num_from=9)

    # ------------------------------------------------------------ 3
    r.h1("3. Design")
    r.p("The design has three levels. A PE does one MAC per cycle. Sixteen PEs form the 4\u00d74 array. A controller feeds the array so that it can multiply large matrices. In this chapter N = 4 is the size of the array, unless N is named as a matrix size.")
    r.h2("3.1 The processing element")
    r.p("Figure 1 shows one PE. In every clock cycle it does three things:")
    r.steps("It multiplies the input from its west neighbour by its stored weight.",
            "It adds the partial sum from its north neighbour and passes the new sum south.",
            "It passes the input, unchanged, to its east neighbour.")
    r.fig("pe.png", "One processing element. The swap flag arriving from the west makes the MUX choose the shadow weight, and also copies it into the active weight.",
          "Block diagram of a PE with shadow and active weight registers, a multiplexer, a multiplier, an adder and output registers", 11.5)
    r.p("All outputs are stored in registers, so a neighbour sees them one cycle later. This is what makes the data move one step per clock. The PE has two weight registers: the **active** weight is in use now, and the **shadow** weight belongs to the next tile. Section 3.4 explains why.")
    r.h2("3.2 The 4\u00d74 array")
    r.p("Figure 2 shows the array. The PE in row r and column c holds the weight W[r][c]. Inputs move east along the rows and partial sums move south down the columns. Each column works out one column of C. When a partial sum leaves the bottom of column c, it has passed all four weights of that column and is a finished result.")
    r.fig("array.png", "The 4\u00d74 array with its input delays (skew, left) and output delays (deskew, bottom).",
          "Four by four grid of PEs; inputs enter from the left through zero to three delay registers, sums leave at the bottom through three to zero delay registers", 12.2)
    r.p("**Skew.** A partial sum needs one cycle to move down one row. The input for row r must therefore arrive r cycles later than the input for row 0, or it would miss the sum it belongs to. The grey boxes on the left of Figure 2 provide this delay.",
        "**Deskew.** For the same reason, column 0 finishes first and column 3 finishes last. The grey boxes at the bottom delay column c by 3 \u2212 c cycles, so that all four values of a result row come out together.",
        "As an example, take the first row of A as 1, 2, 3, 4 and the first column of W as 1, 0, 1, 2. The partial sum in column 0 grows from 1\u00b71 = 1, to 1 + 2\u00b70 = 1, to 1 + 3\u00b71 = 4, to 4 + 4\u00b72 = 12. The value 12 is the first result in Figure 5.")
    r.h2("3.3 Pipelining")
    r.p("In our original version, one input row passed through the four PE rows before the next row could enter. Only one row of PEs was active in each cycle, so utilisation could never be more than 25%, and a 4\u00d74 multiplication took 16 cycles.",
        "The current version is pipelined: a new input row enters in **every** cycle. Input row m reaches the PE at position (r, c) in cycle m + r + c. At any moment the PEs work on different input rows, and this pattern moves through the grid as a diagonal wave. The result of a row appears 2N \u2212 1 = 7 cycles after the row enters. Counting from the first input to the last result, a tile with M rows takes:")
    r.eq("cycles for one tile = M + 2N \u2212 2 = M + 6")
    r.p("The same 4\u00d74 multiplication now takes 10 cycles instead of 16. A tile with more than six rows has three phases. In the **fill** phase (6 cycles) rows go in but no result comes out. In the **stream** phase (M \u2212 6 cycles) a row goes in and a result comes out in every cycle, and all 16 PEs are busy. In the **drain** phase (6 cycles) the last results come out.")
    r.h2("3.4 Double-buffered weights")
    r.p("Pipelining alone leaves one problem. When the next tile needs new weights, the array must first empty itself, and then spend a cycle loading. Every tile then costs 1 + M + 6 cycles, and 7 of those cycles are overhead.",
        "The shadow weight removes this overhead. While the current tile is still being calculated, the next tile's weights are loaded into the shadow registers. A one-bit **swap flag** travels with the first row of each new tile. When the flag reaches a PE, that PE switches to its shadow weight. Because the flag moves together with the data, every PE switches at exactly the right moment, even though the switch happens at different times in different PEs.",
        "There is one rule to respect. The last PE, in the bottom right corner, switches 2N \u2212 2 = 6 cycles after the tile starts. The next weights must not be loaded before that, or they would overwrite a shadow weight that is still waiting to be used. A tile therefore occupies at least 7 cycles. If it has fewer than 7 rows, the rest is filled with bubbles.")
    r.h2("3.5 Tiling")
    r.p("Larger matrices are handled by cutting W into 4\u00d74 tiles. The matrix A does not need to be cut along its rows, because all M rows can be streamed through the same weights. Figure 3 shows the order for an example from our testbench.")
    r.fig("tiling.png", "Tiling of a 9\u00d713 by 13\u00d76 multiplication. The numbers give the order in which the weight tiles run.",
          "Matrix A divided into four column strips and matrix W divided into eight numbered four by four tiles with zero padding at the edges", 13.2)
    r.bullets("Each weight tile is used with the matching strip of four columns of A.",
              "Tiles in the same column strip of W contribute to the same columns of C, so their results are **added together**.",
              "When K or N is not a multiple of 4, the edge tiles are **padded with zeros**.")
    r.p("The number of tiles is \u2308K/4\u2309 \u00d7 \u2308N/4\u2309, where K and N are now the matrix sizes and \u2308 \u2309 means rounding up. The example has 4 \u00d7 2 = 8 tiles.")
    r.h2("3.6 Cycle formulas")
    r.p("With T tiles and M input rows, the total number of cycles is:")
    r.eq("single-buffered:  T \u00d7 (1 + M + 6)", "double-buffered:  1 + (T \u2212 1) \u00d7 max(M, 7) + M + 6")
    r.p("In the second formula, the first 1 is the loading of the first tile. The middle part is one tile after another with no gap. The final M + 6 is the last tile, including its drain. For a large job almost every cycle belongs to the middle part, which is why the array can stay nearly 100% busy.")
    r.h2("3.7 The controller")
    r.p("The controller runs a complete multiplication without help from outside. A and W are first written into on-chip memories. After one `start` pulse, the controller reads the memories, drives the array and collects the results in the C memory. Figure 4 shows its parts.")
    r.fig("controller.png", "The complete accelerator (top) and the states of its controller (bottom).",
          "Block diagram with A, W and C memories around the systolic array, a tag pipeline, and a state machine with IDLE, LOAD, STREAM and DRAIN", 13.2)
    r.table("States of the controller.", [2.4, 13.4], [
        ["State", "What happens"],
        ["IDLE", "Wait for `start`. The memories can be written."],
        ["LOAD", "One cycle: the first weight tile goes into the shadow registers."],
        ["STREAM", "One input row (or bubble) per cycle. Six cycles after each tile starts, the next tile's weights are loaded."],
        ["DRAIN", "No new rows. Wait for the last results, then set `done`."]], num_from=9)
    r.p("**Tag pipeline.** A result row leaves the array 7 cycles after its input row entered, and by then the controller may already be working on the next tile. Each input row therefore gets a small label, which travels through a separate 7-stage pipeline next to the array. The label says which row of C and which columns the result belongs to, and whether it comes from the first tile of its strip. The first tile **writes** its result into C, and the later tiles **add** to it. This also means that C does not need to be cleared before each job.")

    # ------------------------------------------------------------ 4
    r.h1("4. Implementation")
    r.h2("4.1 Two versions of the same design")
    r.p("The design was written in Python and in SystemVerilog, with matching parts (Table 5). The Python model is quick to change and easy to compare with NumPy. The SystemVerilog version describes the real hardware. Agreement between the two in both results and cycle counts gives more confidence than either one alone.")
    r.table("Matching files in the two versions.", [4.6, 4.8, 5.4], [
        ["Part", "Python", "SystemVerilog"],
        ["Processing element", "`pe.py`", "`pe.sv`"],
        ["4\u00d74 array", "`systolic_array.py`", "`systolic_array.sv`"],
        ["Tiling controller", "`control_unit.py`", "`tiled_matmul.sv`"],
        ["Formulas and metrics", "`metrics.py`", "(inside the testbenches)"],
        ["Digit classifier", "`digit_classifier.py`", "`digit_classifier_tb.sv`"],
        ["Tests", "`test_systolic_array.py`", "`systolic_array_tb.sv`, `tiled_matmul_tb.sv`"]], num_from=9, size=9.5)
    r.h2("4.2 Python model")
    r.p("The model is cycle-accurate: its main loop runs once per clock cycle. At the start of each cycle it first saves the old outputs of all 16 PEs, and then updates every PE from those saved values. This copies the behaviour of real registers, which all change at the same clock edge. Without this step, data could pass through several PEs in one cycle.",
        "The `ControlUnit` class does the tiling and can run in single-buffered or double-buffered mode. This lets us measure the effect of double buffering on the same data. Each run counts its cycles and its useful MACs. MACs with padding zeros are not counted as useful.")
    r.h2("4.3 SystemVerilog: the PE")
    r.p("The centre of the PE is only a few lines. The first line chooses the weight, and the rest runs at every clock edge (reset is left out here):")
    r.code("""
assign w_use = swap_in ? shadow_w : active_w;

always_ff @(posedge clk) begin
    if (load_shadow) shadow_w <= weight_in;
    if (swap_in)     active_w <= shadow_w;
    a_out    <= a_in;
    swap_out <= swap_in;
    psum_out <= psum_in + a_in * w_use;
end""")
    r.p("The non-blocking assignment (`<=`) makes all registers change together. The new tile's first MAC already uses the shadow weight through `w_use`, so no cycle is lost by the switch.")
    r.h2("4.4 SystemVerilog: the array")
    r.p("The array uses `generate` loops to place the PEs and to connect each one to its west and north neighbours. Further loops build the skew and deskew registers. The size N is a parameter with the value 4. A 7-bit shift register delays `in_valid` by 7 cycles to produce `out_valid`, which tells the user when a result row is ready. During a bubble, the inputs are forced to zero.")
    r.h2("4.5 SystemVerilog: the controller")
    r.p("The module `tiled_matmul` contains the three memories, the state machine, the tag pipeline and one array. Three parameters set the largest sizes of M, K and N. The sizes of the actual job are given as inputs, so one circuit can run jobs of different shapes. The steps for using it are:")
    r.steps("Write A and W into memory, one value per cycle.",
            "Set the three sizes and pulse `start` for one cycle.",
            "Wait for `done`, then read C. The output `cycle_count` gives the number of cycles used.")
    r.p("The hardware needs one cycle more than the Python model. This cycle writes the last result row into the C memory.")
    r.h2("4.6 The digit classifier")
    r.p("The classifier shows the array doing a real neural network job. It uses the handwritten digits that come with scikit-learn [10]: 1,797 grey images of 8\u00d78 pixels, with pixel values from 0 to 16. We used 1,437 images for training and kept 360 only for testing. The network has two layers:")
    r.eq("64 pixels  \u2192  32 hidden values (ReLU)  \u2192  10 scores, one for each digit")
    r.p("Each layer is one matrix multiplication, followed by adding a fixed number (the bias) to each output. After the first layer, **ReLU** replaces negative values by 0. The digit with the largest score is the answer.",
        "**Whole-number weights.** Training gives decimal weights, but our PEs work with integers. The weights of each layer were therefore multiplied by one scale factor and rounded to whole numbers from \u2212127 to 127. Multiplying all the scores by the same factor does not change which one is the largest. We also worked out the largest sum that could ever occur with these weights: 31,876,751. This is far below the 32-bit limit of 2,147,483,647, so this network cannot overflow.",
        "The file `digit_classifier.py` runs the network twice: once with a plain loop that does one MAC at a time, and once on the array model. The testbench `digit_classifier_tb.sv` runs both layers on the hardware design. Adding the bias, ReLU and choosing the largest score are done outside the array, in Python or in the testbench.")
    r.h2("4.7 Tools")
    r.table("Tools used in the project.", [4.2, 3.2, 8.4], [
        ["Tool", "Version", "Used for"],
        ["Python", "3.13.0", "Cycle-accurate model and its tests"],
        ["NumPy [5]", "2.3.3", "Correct answers for the Python tests"],
        ["scikit-learn [10]", "1.9.0", "Digit images and training the network"],
        ["Icarus Verilog [6]", "13.0", "Simulating the SystemVerilog design"],
        ["Surfer [7]", "VS Code extension", "Viewing the waveforms"],
        ["sv2v [8]", "0.0.13", "Converting SystemVerilog to Verilog for Yosys"],
        ["Yosys [9]", "0.72", "Synthesis and cell counts"]], num_from=9)

    # ------------------------------------------------------------ 5
    r.h1("5. Verification")
    r.h2("5.1 Method")
    r.p("All our tests check themselves. The results are compared, value by value, with an answer that was worked out in a separate way, and the test reports PASS or FAIL. Nobody has to compare numbers by eye. Almost all tests also check the **exact number of cycles or MACs**. A design that gives the right answer too late would therefore fail as well. The command `./run_all.sh` runs everything, and all checks pass on the version described in this report.")
    r.h2("5.2 Python tests")
    r.p("The Python results are compared with NumPy or with exact Python integer arithmetic. There are seven test functions:")
    r.bullets("a small 4\u00d74 multiplication, with its 10 cycles and 64 MACs;",
              "25 rows streamed without a gap, including negative values;",
              "a count showing that every PE does exactly one MAC per input row;",
              "five matrix shapes, four of them not multiples of 4, in both buffering modes;",
              "several tiles back to back, with tiles of 8, 7, 4 and 1 rows;",
              "the cycle formulas for 10\u00d7784\u00d71 in both buffering modes;",
              "very large integers, to confirm that the model does not overflow.")
    r.h2("5.3 SystemVerilog tests")
    r.p("Two testbenches check the hardware (Section 5.5 adds one for digits). The first drives the array directly. The second tests the complete accelerator: it only writes the memories, pulses `start` and waits, so the controller does all the work. Test 1 of each testbench uses fixed matrices whose answer, fully or in part, is also written into the testbench by hand. The other tests compare with a reference calculation inside the testbench. Random values are signed and between \u22128 and 7.")
    r.table("SystemVerilog tests. The simulated cycle count equals the expected one in every test.", [1.5, 6.2, 5.6, 1.5, 1.4], [
        ["Test", "Data", "What it checks", "Cycles", "Result"],
        ["", "**Array testbench**", "", "", ""],
        ["1", "1 tile \u00d7 4 rows, fixed", "Basic result", "10", "PASS"],
        ["2", "1 tile \u00d7 12 rows, random", "Streaming, negative values", "18", "PASS"],
        ["3", "3 tiles \u00d7 8 rows, random", "Weight swap with no gap", "30", "PASS"],
        ["4", "3 tiles \u00d7 4 rows, random", "Bubbles for short tiles", "24", "PASS"],
        ["", "**Controller testbench**", "", "", ""],
        ["1", "4\u00d74 by 4\u00d74, fixed", "Basic result", "12", "PASS"],
        ["2", "9\u00d713 by 13\u00d76, random", "Zero padding", "80", "PASS"],
        ["3", "3\u00d75 by 5\u00d77, random", "Padding and bubbles", "32", "PASS"],
        ["4", "10\u00d7784 by 784\u00d71, pattern", "Long job, adding 196 tiles", "1,968", "PASS"],
        ["5", "64\u00d764 by 64\u00d764, random", "Large job, 256 tiles", "16,392", "PASS"]], num_from=3, size=9.5)
    r.p("The array tests count from the first input to the last output and leave out the first weight load. The controller tests count everything from the weight load to the last write into C. This is why the same 4\u00d74 job shows 10 cycles in one and 12 in the other.")
    r.h2("5.4 Waveforms")
    r.p("Figures 5 and 6 show signals recorded during the array tests. The clock period in the simulation is 10 ns. This value is only a simulation setting, and it says nothing about the speed of real hardware.")
    r.fig("wave_test1.png", "Array Test 1. Four rows of A go in, and four rows of C come out. The red box marks the first result row.",
          "Waveform of test 1: inputs at clock edges 35 to 65 ns and results at 95 to 125 ns")
    r.p("In Figure 5 the first row of A (1, 2, 3, 4) is taken in at the 35 ns clock edge. Its result (12, 8, 7, 13) is there at the 95 ns edge, which is the seventh edge counting from the first one. This confirms the latency of 2N \u2212 1 = 7. From the first input edge (35 ns) to the last output edge (125 ns) there are 10 clock edges, which matches the formula M + 6 = 10. All four columns change together, so the deskew registers work.")
    r.fig("wave_test2.png", "Array Test 2. With 12 rows, the fill, stream and drain phases can be seen.",
          "Waveform of test 2 with the fill, stream and drain phases marked in blue, orange and purple")
    r.p("Figure 6 shows 12 rows sent back to back. For 6 cycles rows go in and nothing comes out (fill). For the next 6 cycles a row goes in **and** a result comes out at every edge (stream). In the last 6 cycles the remaining results come out (drain). The total is 18 cycles.")
    r.h2("5.5 Digit classifier")
    r.p("All 360 test images were run through the sequential loop, the Python array model and the SystemVerilog design. The loop is the reference. In the Python model all 11,520 hidden values and all 3,600 scores are identical to it. In the hardware simulation all 3,600 scores and all 360 chosen digits are identical to it, and the cycle counts match the formula.")
    r.h2("5.6 Testing the tests")
    r.p("Tests are only useful if they fail when the design is wrong. We put six bugs into copies of the code, one at a time, and ran the matching testbench on each. Every bug was detected (Table 8).")
    r.table("Planted bugs and the tests that detected them.", [1.3, 7.8, 2.9, 3.6, 1.8], [
        ["No.", "Planted bug", "Testbench", "Failing tests", "Errors"],
        ["1", "PE adds 1 to every sum", "Array", "1, 2, 3, 4", "208"],
        ["2", "PE ignores the swap flag", "Array", "1, 2, 3, 4", "206"],
        ["3", "Next weights loaded one cycle early (in the testbench)", "Array", "3, 4", "23"],
        ["4", "Next weights loaded one cycle early (in the controller)", "Controller", "2, 3, 5", "1,032"],
        ["5", "Controller always adds to C and never writes", "Controller", "1, 2, 3, 4, 5", "4,199"],
        ["6", "Input row not padded with zeros", "Controller", "2", "54"]], num_from=4, size=9.5)
    r.p("The details are useful too:")
    r.bullets("Bug 3 is not seen by array Tests 1 and 2, because they have only one tile and never load a second set of weights. Tests with several tiles are needed.",
              "Bug 4 is not seen by controller Test 4. Loading one cycle early harms only the PE in the bottom right corner, and a job with a single output column does not use that PE's result.",
              "Bug 6 is seen only by Test 2. There the extra input columns come from memory that was never written, and the simulator marks such values as unknown. If they were ordinary numbers, the padded weights would multiply them by zero. Padding the inputs is therefore a second layer of safety.")
    r.p("We also tried four errors with the digit classifier: bugs 1 and 4, ReLU left out, and one weight changed by 1. The test failed each time. In two of these cases (bug 1 and the changed weight) the accuracy was **still 350 out of 360**. Accuracy alone would have missed them, which is why we compare every score.")

    # ------------------------------------------------------------ 6
    r.h1("6. Results")
    r.h2("6.1 What was measured")
    r.p("We used two jobs. The first, **10\u00d7784\u00d71**, is a 10\u00d7784 matrix times a 784\u00d71 matrix. It has the shape of ten 28\u00d728-pixel images going into one neuron. The second, **64\u00d764\u00d764**, multiplies two square matrices. Three designs are compared: our original version, the pipelined version, and the pipelined version with double-buffered weights. The measures are:")
    r.bullets("**Baseline:** M \u00d7 K \u00d7 N cycles, for a machine that does one MAC per cycle.",
              "**Speed-up:** baseline cycles divided by the cycles of our design.",
              "**Utilisation:** useful MACs divided by (cycles \u00d7 16 PEs).")
    r.h2("6.2 Cycles, speed-up and utilisation")
    r.table("Results of the Python model.", [2.8, 5.2, 2.2, 2.4, 2.6], [
        ["Job", "Design", "Cycles", "Speed-up", "Utilisation"],
        ["10\u00d7784\u00d71", "Baseline (1 MAC per cycle)", "7,840", "1.00\u00d7", "\u2013"],
        ["", "Original", "9,408", "0.83\u00d7", "5.21%"],
        ["", "Pipelined, single-buffered", "3,332", "2.35\u00d7", "14.71%"],
        ["", "**Pipelined, double-buffered**", "**1,967**", "**3.99\u00d7**", "**24.91%**"],
        ["64\u00d764\u00d764", "Baseline (1 MAC per cycle)", "262,144", "1.00\u00d7", "\u2013"],
        ["", "Original", "65,536", "4.00\u00d7", "25.00%"],
        ["", "Pipelined, single-buffered", "18,176", "14.42\u00d7", "90.14%"],
        ["", "**Pipelined, double-buffered**", "**16,391**", "**15.99\u00d7**", "**99.96%**"]], num_from=2)
    r.fig("speedup.png", "Speed-up of the three designs on the two jobs.",
          "Bar chart of speed-up: 0.83, 2.35 and 3.99 for 10 by 784 by 1, and 4.00, 14.42 and 15.99 for 64 by 64 by 64", 14)
    r.p("**The original version was slower than the baseline on the first job** (0.83\u00d7). Only one row of PEs worked at a time, and most of the array held padding zeros. Having 16 multipliers does not help if they are not kept busy.",
        "**Pipelining gives the largest gain.** It cuts the cycles from 9,408 to 3,332 on the first job and from 65,536 to 18,176 on the second.",
        "**Double buffering helps most when M is small.** It removes about 7 cycles per tile. With M = 10 a single-buffered tile costs 17 cycles, so the saving is large: 41% fewer cycles. With M = 64 a tile costs 71 cycles, and the saving is 10%.",
        "**The shape of the job sets a limit.** The first job has only one output column, so only one of the four PE columns does useful work. Its utilisation cannot be more than 25%, and its speed-up cannot be more than 4\u00d7. The final design reaches 24.91% and 3.99\u00d7, so it is already very close to this limit. The square job uses all four columns and reaches 99.96%.")
    r.h2("6.3 Agreement between Python and hardware")
    r.p("The simulated hardware gives the same result matrices as its reference calculation, and needs one extra cycle for the last write into C.")
    r.table("Cycle counts of the Python model and the SystemVerilog controller.", [3.2, 3.2, 3.6, 3, 3], [
        ["Job", "Python model", "SystemVerilog", "Speed-up", "Utilisation"],
        ["10\u00d7784\u00d71", "1,967", "1,968", "3.98\u00d7", "24.90%"],
        ["64\u00d764\u00d764", "16,391", "16,392", "15.99\u00d7", "99.95%"]])
    r.p("The speed-up and utilisation in Table 10 are calculated from the SystemVerilog cycle counts.")
    r.h2("6.4 Digit recognition")
    r.table("Accuracy on the 360 test images.", [9, 3, 3], [
        ["Version", "Correct", "Accuracy"],
        ["Trained network with decimal weights", "350", "97.22%"],
        ["Whole-number weights, sequential loop (reference)", "350", "97.22%"],
        ["Whole-number weights, Python array model", "350", "97.22%"],
        ["Whole-number weights, SystemVerilog design", "350", "97.22%"]])
    r.p("Rounding the weights did not change the answer for any test image. The array gives the same answers as the reference, including the same 10 mistakes, so these mistakes come from the small network and not from the hardware (Figure 8).")
    r.fig("digits.png", "Test images. Top: one correct example of each digit. Bottom: all the mistakes.",
          "Ten correctly recognised digit images from 0 to 9, and the ten misclassified images with the real digit and the answer given", 14.5)
    r.table("Cycles for the matrix multiplications of all 360 images (Python model).", [4.6, 2, 2.8, 2.8, 2.4, 2.6], [
        ["Layer", "Tiles", "Loop cycles", "Array cycles", "Speed-up", "Utilisation"],
        ["1: 64 inputs, 32 outputs", "128", "737,280", "46,087", "16.00\u00d7", "99.98%"],
        ["2: 32 inputs, 10 outputs", "24", "115,200", "8,647", "13.32\u00d7", "83.27%"],
        ["Both layers", "152", "852,480", "54,734", "15.58\u00d7", "97.34%"]], bold_last=True)
    r.p("The hardware simulation takes 54,736 cycles, again one more per layer. Layer 2 is less efficient because it has 10 outputs, which is not a multiple of 4. Its last column strip uses only two of the four PE columns, so its utilisation cannot be more than 10/12 = 83.3%.")
    r.table("Effect of sending several images together.", [4.4, 3, 3, 3, 3], [
        ["Images together", "Loop cycles", "Array cycles", "Speed-up", "Utilisation"],
        ["1", "2,368", "1,066", "2.22\u00d7", "13.88%"],
        ["4", "9,472", "1,072", "8.84\u00d7", "55.22%"],
        ["7", "16,576", "1,078", "15.38\u00d7", "96.10%"],
        ["64", "151,552", "9,742", "15.56\u00d7", "97.23%"],
        ["360", "852,480", "54,734", "15.58\u00d7", "97.34%"]])
    r.p("**One image at a time is a poor fit for this array.** Every tile lasts at least 7 cycles, so a single image leaves most of them empty and gains only 2.22\u00d7. Seven images take almost the same time as one (1,078 cycles instead of 1,066). From 7 images on, the array is nearly full.")
    r.h2("6.5 Circuit size")
    r.p("Yosys turns the SystemVerilog description into a list of basic parts: flip-flops, which store one bit each, and logic cells such as AND, XOR and MUX gates. Yosys could not read array-type ports directly, so the code was first converted with sv2v. We ran both testbenches on the converted code as well, and all nine tests passed with the same cycle counts.")
    r.table("Circuit size in generic cells. The accelerator was synthesised with small 8\u00d78 memories.", [5.6, 2.2, 2.3, 2.2, 2.4], [
        ["Design", "Flip-flops", "Multipliers", "Logic cells", "Total cells"],
        ["One 32-bit multiplier alone", "0", "1", "2,959", "2,959"],
        ["PE, original", "96", "1", "3,115", "3,211"],
        ["PE, current", "129", "1", "3,145", "3,274"],
        ["4\u00d74 array, original", "1,024", "16", "49,498", "50,522"],
        ["4\u00d74 array, current", "2,317", "16", "49,873", "52,190"],
        ["Complete accelerator", "8,714", "18", "68,086", "76,800"]])
    r.bullets("**The multiplier is most of the PE.** One 32-bit multiplier alone needs 2,959 cells, which equals 90% of the 3,274 cells of a PE.",
              "**Double buffering is cheap.** The shadow weight (32 bits) and the swap flag (1 bit) add 33 flip-flops. The PE grows by 63 cells, or 2.0%.",
              "**The whole improvement costs 3.3% more cells.** The array grows from 50,522 to 52,190 cells. In return, the first job needs 4.8 times fewer cycles than the original, and the second job 4.0 times fewer.",
              "**Two extra multipliers** appear in the complete accelerator. Both come from one line of the controller that works out the total number of result rows.")
    r.p("The number of flip-flops in the array more than doubles, but the total hardly changes, because the multipliers are so much larger than the registers. The pipelined single-buffered design was not kept as a separate hardware version, so its size is not known.")
    r.table("Share of each part in the complete accelerator (8\u00d78 memories).", [7.6, 2.6, 2.6, 2.6], [
        ["Part", "Flip-flops", "Logic cells", "Share"],
        ["Memories for A, W and C", "6,144", "15,456", "26.5%"],
        ["Controller", "253", "6,790", "8.6%"],
        ["Systolic array", "2,458", "50,354", "64.8%"]])
    r.p("Table 15 comes from a separate run in which the parts were kept apart. Yosys cannot optimise across the borders between parts, so this run totals 81,455 cells instead of 76,800. It should be used only for the shares. The shares also depend on the memory size: larger memories would take a much larger share.")

    # ------------------------------------------------------------ 7
    r.h1("7. Limitations and Future Work")
    r.h2("7.1 Limitations")
    r.bullets("**Simulation only.** The design has not run on an FPGA or a chip. We have no real clock speed, power or area. Our speed-ups compare numbers of cycles and not seconds. The cell counts use generic gates and cannot be read as chip area.",
              "**Overflow.** The hardware uses 32-bit signed numbers. A result that does not fit wraps around without a warning. Python integers do not have this limit, so the two versions would differ on very large values. The digit network was shown to be safe (Section 4.6), but our tests do not cover a case that overflows.",
              "**Memories are modelled as registers.** They can deliver 16 weights and 4 inputs in a single cycle. Real designs use SRAM blocks with only a few ports, so the memory would need to be split into banks and the timing would change.",
              "**Loading time is not counted.** Our cycle counts begin when A and W are already in memory. Writing them takes one cycle per value, which is 8,624 cycles for the first job. This is more than the 1,967 cycles of the multiplication itself.",
              "**Part of the classifier is outside the hardware.** The hardware does the two matrix multiplications. Adding the bias, ReLU and choosing the digit are done in the testbench, and their time is not counted for the array or for the loop.",
              "**Small dataset.** The images have only 8\u00d78 pixels, and the accuracy comes from one split into training and test images. A different split would give a slightly different value.",
              "**Short tiles waste cycles.** A tile with fewer than 7 rows is filled up with bubbles. The 3\u00d75 by 5\u00d77 test needs 32 cycles for 105 useful MACs, a utilisation of only 20.5%.",
              "**Few output columns waste PEs.** With one output column, at most 25% of the array is used.",
              "**The job sizes are not checked.** The controller trusts the user to give sizes that are not zero and that fit in the memories.")
    r.h2("7.2 Future work")
    r.bullets("**Use 8-bit inputs and weights** with 32-bit sums, as the TPU does. The multiplier is about 90% of a PE, so a smaller multiplier should reduce the circuit size greatly. The digit weights already fit in 8 bits, but the hidden values (up to 7,054 in our test) would have to be scaled down between the layers.",
              "**Use real SRAM** split into banks, and load the next job while the current one is running, so that the loading time is hidden.",
              "**Add the bias and ReLU to the hardware**, so that a whole network runs without help from outside, and try larger images such as the 28\u00d728 pixels of MNIST.",
              "**Run on an FPGA** to measure the real clock speed and power.",
              "**Build larger arrays.** The size is already a parameter, but only N = 4 has been tested. The fill and drain time grows with the size, so larger arrays need longer tiles to stay busy.",
              "**Detect overflow**, or limit results to the largest value, and test very large values.",
              "**Simplify the controller** by replacing its two multipliers with a counter.")

    # ------------------------------------------------------------ 8
    r.h1("8. Conclusion")
    r.p("This project designed a 4\u00d74 weight-stationary systolic array and a controller that uses it to multiply matrices of different sizes. The design exists as a Python model and as SystemVerilog hardware. The two agree in their cycle counts, except for one known extra cycle in the hardware, and both give correct results in all tests.",
        "The main lesson is that **more multipliers are not enough; they must also be kept busy**. Our original array had 16 multipliers, but on the 10\u00d7784\u00d71 job it was slower than a single multiplier working without a break. Pipelining and double-buffered weights changed this without adding any multipliers to the array. On the 64\u00d764\u00d764 job, utilisation rose from 25% to 99.96% and the speed-up from 4.00 to 15.99 times, against a limit of 16. The price was 3.3% more cells in the array.",
        "The array also did what it was proposed for. It recognised handwritten digits with the same scores as a sequential program, 350 of 360 correct, in 54,734 cycles instead of 852,480. This works well only when several images are sent together: a single image gains just 2.22 times.",
        "The tests check both values and timing, and they found all six planted bugs. The results have clear limits: they come from simulation, with simple memories and without loading time. The most useful next steps are smaller number formats, real memories and a test on an FPGA. Even so, the project shows on a small scale the same ideas that are used in the Google TPU: stationary weights, a diagonal wave of data, and a second set of weights waiting for its turn.")

    # ------------------------------------------------------------ refs
    r.h1("References")
    refs = ["H. T. Kung and C. E. Leiserson, \u201cSystolic Arrays (for VLSI),\u201d Technical Report, Department of Computer Science, Carnegie Mellon University, 1978. Available: https://apps.dtic.mil/sti/pdfs/ADA066060.pdf",
            "H. T. Kung, \u201cWhy Systolic Architectures?,\u201d *Computer*, vol. 15, no. 1, pp. 37\u201346, 1982. doi: 10.1109/MC.1982.1653825",
            "N. P. Jouppi *et al.*, \u201cIn-Datacenter Performance Analysis of a Tensor Processing Unit,\u201d in *Proc. 44th International Symposium on Computer Architecture (ISCA)*, 2017. doi: 10.1145/3079856.3080246. Available: https://arxiv.org/abs/1704.04760",
            "Y.-H. Chen, J. Emer and V. Sze, \u201cEyeriss: A Spatial Architecture for Energy-Efficient Dataflow for Convolutional Neural Networks,\u201d in *Proc. 43rd International Symposium on Computer Architecture (ISCA)*, 2016. Available: https://dspace.mit.edu/handle/1721.1/102369",
            "NumPy. Available: https://numpy.org/",
            "Icarus Verilog. Available: https://github.com/steveicarus/iverilog",
            "Surfer waveform viewer. Available: https://surfer-project.org/",
            "sv2v: SystemVerilog to Verilog. Available: https://github.com/zachjs/sv2v",
            "Yosys Open SYnthesis Suite. Available: https://yosyshq.net/yosys/",
            "scikit-learn, optical recognition of handwritten digits dataset. Available: https://scikit-learn.org/stable/datasets/toy_dataset.html"]
    for i, t in enumerate(refs, 1):
        p = d.add_paragraph(); pf = p.paragraph_format; pf.left_indent = Cm(1); pf.first_line_indent = Cm(-1)
        pf.tab_stops.add_tab_stop(Cm(1)); r.runs(p, f"[{i}]\t{t}", size=11)

    r.h1("Appendix: Repeating the Results")
    r.p("The commands below are run from the project folder.")
    r.table("Commands that produce the numbers in this report.", [6, 10], [
        ["Command", "What it gives"],
        ["`./run_all.sh`", "All Python and SystemVerilog tests, the digit classifier, and the cycle counts, speed-up and utilisation of the current design"],
        ["`python3 digits/train_digits.py`", "Trains the digit network again (the trained network is already saved)"],
        ["`./synth/run_yosys.sh`", "All circuit sizes, for the original and the current version"],
        ["`git show 2c99224`", "The first commit, which contains the original version. Its numbers come from running its files in a separate copy."]], num_from=9)
    r.p("The figures for the original version on the 64\u00d764\u00d764 job come from running its own `ControlUnit` on the random matrices that the current Python example uses (seed 339). The result was checked against NumPy. The planted bugs of Section 5.6 were made in temporary copies and are not part of the project files.")
