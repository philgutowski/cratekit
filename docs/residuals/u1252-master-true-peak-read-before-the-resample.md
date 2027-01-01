---
title: The master's reported true peak is loudnorm's figure from before the last resample, so a master can pass its ceiling unreported
found: at the review of #2130, U1252, 2027-01-01.
issue: no
---

**The mechanism.** `parse_output_loudness` reads `output_tp` from the encode's loudnorm report, and the chain resamples to the source's rate after loudnorm. In dynamic mode loudnorm limits at 192 kHz and the resample overshoots; in linear mode the figure behaves as a sample peak. The cause of the overshoot is argued from the chain, not isolated.

**Measured cost.** ffmpeg 6.1.1, 24 s of synthesized kick and hats at the default level: told -1.00 dBTP, the finished FLAC -0.54 dBFS sample peak and -0.21 dBTP. Four of four bright sources that took dynamic mode at the ceiling read -0.3 to -0.8 dBTP. Linear mode: told -3.18, measured -1.9, no ceiling passed. With `--lufs -5` the same source is told -1.00 dBTP and the master measures +0.9 dBTP with a sample at full scale. The same before U1252.

**Closes when:** the finished master is measured, or the figure is labelled as what it is. Ledger only: U1251 (#2129) refuses dynamic mode, where every ceiling breach was measured, so read it again after that lands and file an issue if a linear master still passes its ceiling.
