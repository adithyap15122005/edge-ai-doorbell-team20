# The Doorbell That Reads Your Hand

**Team 20 · ontheedge · AI255TBD Edge AI · Assignments 3 and 4**

We trained a gesture classifier on synthetic motion-sensor data, built a NumPy quantiser, and deployed four versions of the model to an ESP32-S3. The computer streamed raw test windows. The board ran the classification locally.

## Results

Each result is based on the same 120 held-out windows. We ran each model on the ESP32-S3 twice. Warm timing below is the mean of the two runs at each model's fastest measured setup.

| Model | Correct with plain C | Correct at fastest setup | Weights and biases | Fastest warm setup |
|---|---:|---:|---:|---|
| Float | 115/120 (95.83%) | 115/120 | 162,968 B | 2,241.65 µs · SRAM + C |
| PTQ8 | 115/120 (95.83%) | 115/120 | 41,048 B | 622.38 µs · SRAM + SIMD |
| PTQ2 | 62/120 (51.67%) | 60/120 | 41,048 B | 622.40 µs · SRAM + SIMD |
| QAT2 | 108/120 (90.00%) | 108/120 | 41,048 B | 622.37 µs · SRAM + SIMD |

All four models had **120/120 class agreement with Python using plain C**. PTQ8 also agreed with the float model on all 120 predictions. Quantisation-aware training raised two-bit accuracy by **38.33 percentage points** in the plain C comparison.

**Deployment choice:** PTQ8 in internal SRAM with SIMD. It retained the float baseline's accuracy at about one-quarter of its stored weight-and-bias size. SIMD was **5.22×** as fast as the plain C kernel in SRAM for this model. Both two-bit models used byte-per-weight storage in the measured sketch. Packing their weights would require a decoding step or a different inference kernel.

![PTQ and QAT accuracy across weight precision](ptq_vs_qat.png)

## Files to review

| Artifact | Contents |
|---|---|
| [Executed notebook](doorbell_gesture.ipynb) | All nine tasks, the four quantiser TODOs, training outputs, comparisons with the board, and plots |
| Model archives | [Float](model_float.npz), [PTQ8](model_ptq8.npz), [PTQ2](model_ptq2.npz), and [QAT2](model_qat2.npz) |
| Main board captures | [Float](results_float.json), [PTQ8](results_ptq8.json), [PTQ2](results_ptq2.json), and [QAT2](results_qat2.json) |
| [Board repeats](bench_repeat/) | An independent second capture for every model |
| [Firmware](doorbell_gesture/) | One Arduino sketch, the inference code, and the model header from the last upload (QAT2) |
| Other figures | [Gesture traces](gestures.png), [placement timings](placement.png), and [deployment comparison](verdict.png) |
| [Experiment log](EXPERIMENT_LOG.md) | Predictions recorded before the Team 20 runs |
| [Original assignment brief](ASSIGNMENT_BRIEF.md) | Course instructions, marking requirements, and submission details |

## How the experiment worked

1. **Data and training.** Six gestures were represented as two-second windows sampled at 50 Hz on three accelerometer and three gyroscope channels. The MLP used 600 training windows and was evaluated on 120 separate windows.
2. **Quantisation.** The notebook calibrated activations using 300 training windows. It sweeps 8, 6, 4, 3, and 2-bit weights, uses int32 bias and dot-product accumulation, and compares PTQ with QAT.
3. **Board parity.** Each uploaded model reported the SHA-256 fingerprint of its archive through the INFO command. The runner checked that fingerprint and captured the predicted class for every test window.
4. **Timing.** We tested flash, internal SRAM, and PSRAM. Each condition used 200 warm and 100 cold inferences per run. Int8 models used plain C, ESP-NN ANSI C, and ESP-NN SIMD. The timed interval covers preprocessing and inference on the board and excludes serial transfer and the cache-eviction sweep.

## Reproduce the run

### 1. Run the notebook

Use Python 3.12 and uv. The measured run used Python 3.12.12, NumPy 2.2.6, and PyTorch 2.7.1 CPU. From the repository root on Windows:

~~~powershell
uv venv --python 3.12 .venv
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m jupyterlab
~~~

Run the cells in order with Team 20 selected. Use the committed archives to reproduce the published hardware experiment. If retraining changes an archive fingerprint, re-export, upload, and measure that archive before comparing results.

### 2. Configure Arduino and capture a model

Use Arduino-ESP32 core 3.3.12 and select **ESP32S3 Dev Module**, **Hardware CDC and JTAG**, **USB CDC On Boot enabled**, **OPI PSRAM**, **16 MB flash**, and **16M Flash (3MB APP/9.9MB FATFS)**. The firmware also accepts commands through the USB-to-UART bridge. Close any serial monitor before running the measurement script.

Find the port and export the desired model from the repository root:

~~~powershell
.\.venv\Scripts\python.exe board_link.py ports
.\.venv\Scripts\python.exe export_model.py model_ptq2.npz
~~~

Upload [the sketch](doorbell_gesture/doorbell_gesture.ino). Then replace COM3 below with your port if needed:

~~~powershell
.\.venv\Scripts\python.exe board_link.py --port COM3 info
.\.venv\Scripts\python.exe run_on_board.py --team 20 --port COM3 --expect model_ptq2.npz --out .tmp/video_ptq2.json
~~~

For QAT2, export model_qat2.npz, upload again, and use model_qat2.npz and .tmp/video_qat2.json in the last command. These output paths preserve the committed benchmark captures.

To rerun and replace the full capture set, use [the PowerShell helper](tools/measure_board.ps1). Supply a build path without commas and pass -ArduinoCli with the full path to the Arduino CLI if it is missing from PATH.

~~~powershell
.\tools\measure_board.ps1 -Port COM3 -BuildRoot D:\team20-doorbell-build
~~~

## Demo and submission

| Time | Speaker | Show or explain |
|---|---|---|
| 0:00–0:50 | Member 1 | Physical board, gesture traces, the data split, and the float baseline |
| 0:50–1:40 | Member 2 | PTQ2 INFO and a completed board run. Explain the three weight codes and int32 bias. |
| 1:40–2:30 | Member 3 | QAT2 INFO and a completed board run. Explain how training with rounding restores accuracy. |
| 2:30–3:20 | Member 4 | Warm and cold timing, the SIMD speed-up, and the PTQ8 deployment decision |

The submission requires the public repository link, the separate PDF report, and the Google Drive video link with **Anyone with the link** access. Confirm completed member contributions for the report and use the Classroom form when it is posted. The published deadline is **Sunday, 13 December 2026 at 11:59 PM IST**.
