# WSG 018 S11D R4a · 五通道 · 4 MHz

2026-12-28 · [发布页](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r4a) · [Windows x64 播放器](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r4a/wsg-board-s11d-r4a-player-win64.zip) · [完整硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r4a/wsg-board-s11d-r4a-hardware.zip) · [SHA256](SHA256SUMS)

**五路独奏、合奏、静音与恢复通过实板短测。** 4 MHz 时钟下，五个声部每路占 42 拍，一帧 210 拍，每声部更新率约 19.048 kHz。保留 20 位相位、16 种波形、32 点 × 4 位波表和 4066 加权音量。音量为零时，U4 输出固定波点 8，相位继续累加。音量恢复后，波形从当前相位继续。

## 升级与接线

[立创标准版工程 WSG 018 S11D R4a 5CH 4MHz](https://lceda.cn/editor#id=c887b6afcd0c45dbb2d498b203a478e1|12989a79210342aa946267dd52b15726) · [第 1 页数字核心](../../../WSG-57910/11D/R4-five/R4a/EDA/01/sheet.svg) · [第 2 页模拟输出](../../../WSG-57910/11D/R4-five/R4a/EDA/02/sheet.svg)

|起点|需要烧录|保持原片|
|---|---|---|
|R4 五通道|U4、U6|U10、U13|
|[R3c 六通道](../s11d-r3c/README.md)|U4、U6、U10|U13|
|新装 R4a|U4、U6、U10、U13|—|

从 R4 或 R3c 升级时，断电并断开 USB，把 U4-30 从 GROUP 移到 DQ7，可接 U2-19。确认 GROUP 的 U12-19、U10-1、U2-1 仍互通，且与 DQ7 隔开。USB 桥和模拟区保持原接法。使用硬件包顶层 `ROM/` 内的 SST39SF040 镜像，每片 524288 字节，烧后按[位号与 SHA-256](../rom.csv)回读核对。

## 播放

完整解压播放器包，安装 Windows x64 FTDI D2XX 驱动，关闭旧播放器后运行 `Start.cmd`。纯 C 后端使用 USB 位置 26 的 FT232H，网页固定在 [127.0.0.1:18308](http://127.0.0.1:18308/)，声音由实板输出。曲库默认取 Windows 音乐目录，也可在启动前把 `WSG_MIDI_ROOT` 设为本地曲库路径。六通道驱动会向不再扫描的 CH5 请求应答，请使用五通道播放器。

从源码重建时，播放器包内已附完整源码，可直接用 MinGW-w64 编译。若从 Git 仓库运行 `prepare_player.py`，需要包含 R3c 提交 `1b4ae13` 的历史。ROM 生成和实测脚本使用 Python 3.10 或以上版本与 NumPy，实板读写另需 `ftd2xx`。

## 实测范围

插回漏装的 U6 后，五轮完成的测试累计 21,531 笔握手，73 组五路双读均符合预期。音量码 1、2、4 的目标频点幅度依次上升。零音量对照未再检出 R4 中随音高变化的明显残音。两次采集增益未校准，不能据此给出绝对降噪量。

五轮禁写检查在 1,600 个采样中记录到 2 个 ACK 高电平，分别出现在静音对照和切档测试。另有一次切档测试因采集时钟停滞而中止，未计入上述五轮。长时间播放稳定性仍待验证。

[接线与 ROM](../../../WSG-57910/11D/R4-five/R4a/README.md) · [实板测试记录](../../../WSG-57910/11D/R4-five/runs/R4a.md) · [五通道播放器源码说明](../../../WSG-57910/11D/R4-five/README.md)
