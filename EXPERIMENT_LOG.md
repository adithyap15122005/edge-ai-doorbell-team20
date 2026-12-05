# Team 20 experiment log

## Predictions recorded before training and timing

- PTQ should track float at 8 and 6 bits. I expect the biggest drop by 2 bits, where each weight has only three possible codes and many become zero. QAT should recover some of that loss by adapting the weights to the rounding grid.
- LLM forecast for placement: internal SRAM should be the most consistent because it does not need the external memory cache. Warm and cold probably differ more for flash and PSRAM. Do not assume the warm gap disappears: the quantised payload is about 40 KiB, so a sequential sweep may overflow the cache. The relative ordering of flash and PSRAM depends on access and the board configuration.
- LLM forecast for ESP-NN: SIMD should help the two hidden dot products. Its whole-model speed-up should be smaller because input preprocessing and the last layer remain scalar. Portable C might be close to the plain loop. With fixed-point requantisation, some near-tied outputs can change. There is no guaranteed ordering of disagreement rates by bit width.

These are Codex-assisted forecasts captured before the Team 20 measurements. Use the notebook and report to compare them with the observations.
