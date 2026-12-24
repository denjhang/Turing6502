# WSG 017 S11D R2 · Inst16 v3 Piano · Windows 纯 C 播放器

2026-12-25 · [发布页](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r2-inst16-v3) · [Windows x64 播放器](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2-inst16-v3/wsg-board-s11d-r2-inst16-v3-player-win64.zip) · [完整硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2-inst16-v3/wsg-board-s11d-r2-inst16-v3-hardware.zip) · [SHA256](SHA256SUMS)

**已有 S11D R2 实板可以直接更新播放器。** 解压 player-win64，运行根目录 Start.cmd。需要 FTDI D2XX 驱动和 USB 位置 26 的 FT232H。播放器使用 127.0.0.1 的 18308 端口，运行无需 Python。请先退出旧版服务。

- Piano priority 右侧新增 **Lift** 滑块。0 沿用原始力度，+1 至 +3 提高起音，强音保留余量。切换时保持播放进度。ADSR 和 Draw 沿用原衰减比例，释放可回零。
- U4 的 8 号槽改为原声钢琴，14 号电钢琴和 3 号 YM2163 钢琴独立保留。由 Inst16 v2 升级波表只换 U4。已装 v3 无需烧录。请在 Edit instrument → Playback settings 中按实物选择 U4 ROM。
- 纯 C 播放线程用 QPC、Windows 高精度定时器、MMCSS 和 D2XX，保留 S11D 的双边沿 ACK。Start-isolated.cmd 是特定 32 线程电脑的可选模式，播放期间会临时调整播放器及匹配的 Codex 桌面进程的 CPU 亲和性。
- hardware 包含播放器、两页原理图、网表、四片 SST39SF040 镜像、源码和实测档案。只用根目录 ROM 中的镜像烧录。个人 MIDI、录音和未验证的改板方案未随包发布。

4 MHz 实板静音传输对照中，BWV 847 前奏曲共 15,447 笔播放请求，最长 2.25 ms，曲终双读一致。该轮在加入 Lift 前完成。随后用 31 首 MIDI 离线比较包络，另检查四档预览。未采集新版模拟输出，原声钢琴槽的音量补偿暂用公共平均曲线。

[调试记录与限制](https://github.com/denjhang/Turing6502/tree/wsg-board-s11d-r2-inst16-v3/WSG-57910/11D/R2/runs/20261225-playback) · [播放器说明](https://github.com/denjhang/Turing6502/tree/wsg-board-s11d-r2-inst16-v3/WSG-57910/S11A-player)
