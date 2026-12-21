# Namco WSG 的音量电路与本项目的音质目标

2026-12-21，资料核对。未改动接线、ROM 或 EDA。

新增 [DAC 成本与 7545 到货测试](WSG音源DAC选型与7545到货测试.md)。SCC 是试听和测量的对照目标，12 位是候选输出位宽。

## 哪些电路集成了

- Pac-Man 的波形与音量在 2M 同步锁存，两部分经过加权电阻和 4066 形成模拟输出。[原图声音区](../WSG/legacy/74HC-Chiptune/reference/Namco%20WSG/wsg.png)与 [MAME 驱动开头的硬件说明](https://github.com/mamedev/mame/blob/master/src/devices/sound/namco.cpp)可互相对照。
- Pole Position 的四路输出还用到 4051 复用、分路调音量和引擎声混入。见同一份 MAME 硬件说明。
- [南梦宫访谈第一章](https://funfare.bandainamcoent.co.jp/9012/)记载 Super Pac-Man 时期的 C15 支持八声部。[MAME](https://github.com/mamedev/mame/blob/master/src/devices/sound/namco.cpp)说明 15XX 没有自己的 DAC，PROM 样点流交给独立 99XX。CUS30 自供波形样点，同样配合 99XX 工作。
- [Caius 的 CUS99 逆向与实机试验](https://jammarcade.net/namco-cus99-reproduction/)确认 16 脚单列器件包含 4 位 DAC 和模拟开关调幅功能，复刻板在 Pac-Land 上工作。公开照片和引脚图不足以证明内部全部电阻值、开关型号或是否单片集成。不可把这部分画在 C15/C30 芯片内部。
- [南梦宫访谈第二章](https://funfare.bandainamcoent.co.jp/13901/)说明后来的 C140 采用数字音量乘法和立体声累加，24 路 PCM 混合需要约 16 位级别的 DAC。数字处理可以保留足够精度。
- [NESdev 的 N163 实测和行为说明](https://www.nesdev.org/wiki/Namco_163_audio)支持线性音量和每 15 个 CPU 周期轮换一个声部。NTSC 八声部完整轮换约 14.9 kHz，存在可听啸声。该证据不能判定其内部是否沿用相同模拟开关。

## 验收对象

[Gigatron 官方 FAQ](https://gigatronttl.eu/posts/160.html)中的默认音频有四个软件声部，每声部内部 6 位，取总和最高 4 位送电阻 DAC，四条扫描线更新一次。6.25 MHz、每行 200 周期时为 7812.5 次每秒。另装 8 位 DAC 或其他 ROM 的版本应按实机另测。

本项目把明显优于原版 Gigatron 的小音量表现作为目标，旧 PSG3 单声部是更贴近用途的听音对照。先用同一音高和近似相同波形，按大音量段基音对齐一次增益，再固定录音链，比较整条衰减的基音、2～5 kHz 和 5～10 kHz 杂散、静音扫音量时的瞬态。不同采样率要分别报告共同带宽和全听域结果。合格后再测三声部轮换。没有同条件实机录音前，不宣布胜过 GT。

从 [013B 计划](../实板实验档案/013B-20261221-音量算法离线对照/音量调节路线.md) 到 014O 的双片实板对照，已确认固定中点切换音量也能产生突发。旧版四位并接不作规格。后续同时检查波形码与音量码的交接时刻、模拟中点偏差和输出滤波，见[复音刺啦声与原机 4066](WSG复音刺啦声与原机4066.md)。
