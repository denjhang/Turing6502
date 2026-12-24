# WSG 017 S11D R2 · 四声部异步写入实板版

2026-12-24 · [下载硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2/wsg-board-s11d-r2-hardware.zip) · [发布页](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r2) · [SHA256](SHA256SUMS)

4 MHz，四声部，20 位相位与步长，8 种波形，16 档音量。每帧 168 拍，每声部约 23.81 kHz。9 片数字逻辑加 3 片模拟 IC。主机发参数，实板继续扫描。沿用 4066 和加权电阻网络。

## 实板结果

- 安吉拉版 BWV 883 赋格全曲 238.3 秒，解析 1,607 个音符。下降锯齿切换至正弦，动态力度和钢琴衰减。9,723 次播放参数应答，未报通信错误。曲终静音后 24 字节双读一致。操作者反馈播放流畅，未录制模拟输出。
- 静音连续性测试的 20 个窗口均与 42 微秒帧周期相符。独立动态步长核对有 3/1,536 次读回不符，后续定向位读未复现。保留首轮异常，未认定原因。表外音高分段写入仍可能短暂出现中间频率。

## 使用

**只适用于 S11D R2 接线。** 从 S11A 迁移需改线并重烧 U4、U6、U10、U13。只烧硬件包根目录 ROM 中的四份 SST39SF040 镜像，每片 512 KiB，偏移 0。U4 的 19、20、21 脚留空。C6、C7 为输入，禁止使用旧版播放器。

解压后在 Windows 运行 WSG-57910/S11A-player/start.cmd，核对页眉 S11D R2。需要 D2XX、Python、ftd2xx、mido。默认匹配 FT232H 位置 26，使用本机 MIDI。包内有两页原理图、BOM、合并网表、改线表、ROM、驱动、H5 播放器及实验记录，不包含 MIDI 或录音。

硬件包 SHA-256 为 `f102f3e5325ed986df31b02aa731a0148d722f968ff24475f819574643cd1eb6`。

[接线与图纸](../../../WSG-57910/11D/R2/README.md) · [实板记录](../../../WSG-57910/11D/R2/runs/README.md) · [播放器](../../../WSG-57910/S11A-player/README.md)
