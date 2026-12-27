# WSG 018 S11D R3c · 4 MHz 六声部实板实验版 · Windows 纯 C 播放器

2026-12-28 · [发布页](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r3c) · [Windows x64 播放器](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r3c/wsg-board-s11d-r3c-player-win64.zip) · [完整硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r3c/wsg-board-s11d-r3c-hardware.zip) · [SHA256](SHA256SUMS)

**六声部已实板试听，仍有错音和明显高频噪音。** 与六路首版相比，用户反馈稳定性有所提升。建议保留四声部 [R2 Inst16 v3 Piano](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r2-inst16-v3) 作对照，两版的接线、ROM 和频率表不同。

- 4 MHz，六路独立 20 位步长和相位，16 种波形，32 点 × 4 位，4066 加权音量。每槽 42 拍，每帧 252 拍，每声部更新率 15.873 kHz。数字区 9 片，模拟区 3 片，保留现有 DAC。
- U10 负责换组，U13 计算段地址，U4 退出换组控制。**只烧完整硬件包根目录 ROM 中的四片**，U4、U10、U13 用 R3c，U6 沿用六路 R3 Inst16 v3。三根跳线的换位表仅适用于 R3a 起点。
- Windows x64 安装 FTDI D2XX，完整解压后运行 Start.cmd，使用 USB 位置 26 的 FT232H 和本机端口 18308。纯 C 后端保留双边沿 ACK，支持六声部键盘、寄存器读回、力度调整和乐器编辑。音频由实板输出。可选 Start-isolated.cmd 会在特定 32 线程系统上临时调整进程亲和性。
- player-win64 提供播放器，hardware 另含原理图、合并网表、烧录镜像、源码、离线检查和原始日志。未包含个人 MIDI、录音和五声部候选。

**实测边界**　插回 U6-31 后单轮静音检查通过，含收尾共 2,334 笔握手。九轮保持复测在首轮中止。REQ 保持低、C3～C5 翻转后，CH0 步长由预期的 0550Fh 连续两次读成 B550Fh。尚不能区分存储改变和读回错误。后续试听未做同步采音，无法据此确定错音或噪音来源。

[接线与镜像](https://github.com/denjhang/Turing6502/tree/wsg-board-s11d-r3c/WSG-57910/11D/R3c) · [调试记录](https://github.com/denjhang/Turing6502/tree/wsg-board-s11d-r3c/WSG-57910/11D/R3c/runs) · [播放器说明](https://github.com/denjhang/Turing6502/tree/wsg-board-s11d-r3c/WSG-57910/S11A-player)
