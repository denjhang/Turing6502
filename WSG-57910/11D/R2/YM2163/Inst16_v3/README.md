# S11D R2 · Inst16 v3 Piano · U4

2026-12-25。实板已换装并试听。沿用 R2 的 4 MHz、四声部、20 位步长和 32 点 × 4 位波表。只把 v2 的 8 号 Recorder 换成 Acoustic Piano。其余 15 个槽、读回位、寻址和接线不变。新增芯片和跳线均为零。

配套纯 C 上位机已完成[实板静音传输测试](../../runs/20261225-playback/README.md)。该轮未录制模拟输出，不能据此判断换波时的听感。

1. 播放器停止后点 Registers → Release USB，断开供电和 USB 再取 U4。
2. 按实物核对 SST39SF040。用 TL866 或 T48 载入[全片二进制](U4_S11D_R2_Inst16_v3_Piano_SST39SF040.bin)，起始地址 0x00000，末地址 0x7FFFF，共 524288 字节。烧录后全片校验，文件摘要见 [SHA256SUMS](SHA256SUMS.txt)。不重烧 U6、U10、U13。
3. 装回 U4 后上电，在[播放器](http://127.0.0.1:18308/)选择 Edit instrument → Playback settings → U4 ROM → Inst16 v3 · Piano，点 Save & apply。恢复[旧版](../README.md)时同时换回 v2 镜像和菜单设置。

| 预设 | U4 槽 | 说明 |
|---|---:|---|
| Acoustic Piano | 8 | 原声钢琴近似单周期波，增强第二、第三谐波 |
| Electric Piano | 14 | 保留 v2 电钢琴波，独立 ADSR，AR / DR / SL / RR 为 14 / 6 / 1 / 2 |
| YM2163 · Piano | 3 | 保留 YM2163 钢琴波与 Draw 包络 |

Flute 借用正弦波并保留原有包络。8 号的音量曲线暂用公共平均值估算，不能套用竖笛的实测值。新波不含录音或曲目，未模拟击弦噪声及琴弦的非谐性。

在本目录执行 `python -B build_v3.py` 根据固定摘要的 v2 镜像重建。再执行 `python -B ../verify_inst16.py --v3`。全地址比对有 20480 字节变化，仅涉及槽 8 低四位。模型验证四声部共 2048 个锁存点，不含模拟链路和器件传播延迟。
