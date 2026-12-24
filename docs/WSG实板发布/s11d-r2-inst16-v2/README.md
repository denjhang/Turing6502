# WSG 017 S11D R2 · Inst16 v2 实板版

2026-12-24 · [下载硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2-inst16-v2/wsg-board-s11d-r2-inst16-v2-hardware.zip) · [发布页](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r2-inst16-v2) · [SHA256](SHA256SUMS)

在 S11D R2 上只更换 U4，接线和 U6、U10、U13 保持原样。4 MHz、四声部、20 位相位和步长，每声部约 23.81 kHz。

## 乐器和播放器

- U4 提供 16 种波形，含四种基础波、按手册近似的 YM2163 音色及竖笛、小提琴、吉他、管风琴、手风琴、钢片琴、电钢琴和双簧管。上行锯齿兼作 YM 弦乐。
- 乐器编辑器支持钢琴衰减、四段可独立选波的 ADSR、32 格手绘包络和 YM2163 包络，更新周期可调。演奏中换乐器保持播放进度。切歌复用 USB 连接。
- 先停止播放，在 **Edit instrument → U4 ROM → Inst16 v2 → Save & apply** 选择实装波表。播放器无法自动识别 ROM。保留原版 U4 时选 Standard。

## 实板记录和限制

16 个波形槽在 CH0 逐一回读正确，F4 基频估计为 349.279～349.347 Hz。BWV 883 赋格选段两轮各切换 7 次乐器，合计 2,776 次 ACK，停止后四路静音且双读一致。复音采集在 Peak 15 和 8 时分别有 1,045 和 212 个触顶样本，过载位置尚未确定。跨组换波、首次打开 USB 仍可能出现瞬态。

## 使用

仅适用于 S11D R2。烧录用硬件包根目录 ROM 下的 SST39SF040 镜像，每片 512 KiB，偏移 0，写后全片校验。已升级的板子无需再烧。Windows 下启动 WSG-57910/S11A-player/start.cmd，需 Python 3.10+、D2XX、ftd2xx 和 mido。包内含两页原理图、网表、驱动、播放器、测试记录和校验值。MIDI 和录音留在本机。

硬件包 SHA-256 为 `f1edf1521678fde288d938574d71c17fd348c8e54dc2f8deddfda0af279e307b`。

[U4 镜像](../../../WSG-57910/11D/R2/YM2163/U4_S11D_R2_Inst16_v2_SST39SF040.bin) · [波形表和实测](../../../WSG-57910/11D/R2/YM2163/README.md) · [接线和原理图](../../../WSG-57910/11D/R2/README.md) · [切歌与延迟](../../../WSG-57910/11D/R2/runs/20261224-switch/README.md) · [播放器](../../../WSG-57910/S11A-player/README.md)
