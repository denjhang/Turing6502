# 分立 TTL 音源实板档案

[实板规模、时基与验收](实板规模与验收.md) · [旧库逐份核对](资料核对.md) · [芯片、版本与上位机](硬件与控制.md) · [声音复核与槽位分析](声音复核.md) · [资料哈希](index/sources.csv) · [视频与资料对应表](index/map.csv)

28 条 1080p 录像，共 21 分 43.1 秒，426.9 MiB。编号沿用合集顺序，01 最新，28 最早。时间取发布记录。

查表波形能直接对到 rev.d。最后一轮 PCM 实验记录到 rev.e3，视频不能证明 e2 双模式已经跑通。作者确认的硬件范围是 CJMCU FT232H 桥接、多片 161 分频和寻址、SST39SF010 / 040 存波形、7524 输出。

从 [07 同音换波](notes/07.md)、[06 脉宽](notes/06.md)、[10 多板全景](notes/10.md)、[03 实物丝印](notes/03.md) 和 [25 简谱](notes/25.md) 开始。

![全景](frames/10-30.72.jpg)

|编号|独立笔记|媒体|对应程度|
|---|---|---|---|
|01|[分立TTL PCM 程控鼓机 Demo 3](notes/01.md)|[原视频](https://www.bilibili.com/video/BV1qgN66xEvs/)|同日实验记录|
|02|[分立TTL PCM 程控鼓机 Demo 2](notes/02.md)|[原视频](https://www.bilibili.com/video/BV1qgN66xE4o/)|听音与时序对照|
|03|[分立TTL PCM 程控鼓机 Demo 1](notes/03.md)|[原视频](https://www.bilibili.com/video/BV197N66DE4K/)|器件特写与录音|
|04|[分立TTL WSG 快速波形切换测试2](notes/04.md)|[原视频](https://www.bilibili.com/video/BV1GyN86pEg6/)|终端直接对应 rev.d|
|05|[分立TTL WSG 快速波形切换测试](notes/05.md)|[原视频](https://www.bilibili.com/video/BV13yN86pEUj/)|同场景对照|
|06|[分立TTL WSG 占空比调整测试](notes/06.md)|[原视频](https://www.bilibili.com/video/BV1ayN86pEJT/)|终端与字节对应|
|07|[分立TTL WSG 波形切换测试](notes/07.md)|[原视频](https://www.bilibili.com/video/BV1y5Nt6NEx3/)|终端、频谱、ROM 对照|
|08|[分立TTL PSG 4bit 锯齿波合成测试](notes/08.md)|[原视频](https://www.bilibili.com/video/BV13WNQ6jEiX/)|结构候选 rev.a|
|09|[分立TTL PSG 4bit 三角波合成测试](notes/09.md)|[原视频](https://www.bilibili.com/video/BV1aWNQ6jEWd/)|结构候选 rev.b|
|10|[Discrete TTL PSG3 - Music & Rhythm](notes/10.md)|[原视频](https://www.bilibili.com/video/BV19UMa6ME2T/)|命令直接对应 v0.4|
|11|[Discrete TTL PSG2 - Music & Rhythm](notes/11.md)|[原视频](https://www.bilibili.com/video/BV19SMa6qEjc/)|标题 PSG2，实际命令 v0.4|
|12|[Discrete TTL PSG - LFSR Noise Sweep](notes/12.md)|[原视频](https://www.bilibili.com/video/BV1SZMa6wEbR/)|界面对应，版本未唯一确定|
|13|[分立TTL PSG LFSR噪音 编程控制](notes/13.md)|[原视频](https://www.bilibili.com/video/BV1kKMb6gEtG/)|终端直接对应 v0.3|
|14|[自制分立TTL PSG 软件控制 音色/占空比切换](notes/14.md)|[原视频](https://www.bilibili.com/video/BV1yuMc6eEpc/)|终端直接对应 v0.3|
|15|[自制分立TTL PSG 软件控制 噪音频率切换](notes/15.md)|[原视频](https://www.bilibili.com/video/BV16EMc6tEa4/)|界面与曲库对应|
|16|[自制分立TTL PSG 占空比/音色/噪音 软件控制切换](notes/16.md)|[原视频](https://www.bilibili.com/video/BV16EMc6tEjy/)|同期实物对照|
|17|[分立TTL PSG 白噪实验](notes/17.md)|[原视频](https://www.bilibili.com/video/BV1t8Tn6ZEop/)|早期实物|
|18|[分立TTL PSG 音色切换 3](notes/18.md)|[原视频](https://www.bilibili.com/video/BV1U8Tn6ZEPb/)|早期实物|
|19|[分立TTL PSG 音色切换 2](notes/19.md)|[原视频](https://www.bilibili.com/video/BV1yBTn6pEeq/)|早期实物|
|20|[分立TTL PSG 音色切换](notes/20.md)|[原视频](https://www.bilibili.com/video/BV1NBTn6WEjJ/)|早期实物|
|21|[分立逻辑TTL PSG 自制简谱宏 演奏Demo 带音量和颤音控制](notes/21.md)|[原视频](https://www.bilibili.com/video/BV1zrTz6AEqb/)|终端与曲谱对应 v0.2|
|22|[分立逻辑TTL PSG 自制简谱宏 演奏 叮叮当 带音量和颤音控制](notes/22.md)|[原视频](https://www.bilibili.com/video/BV1fkTz6aEnd/)|曲谱和录音对应|
|23|[分立逻辑TTL PSG 自制简谱宏 演奏 粉刷匠 带音量和颤音控制](notes/23.md)|[原视频](https://www.bilibili.com/video/BV1zkTz6aETC/)|终端与曲谱对应|
|24|[分立逻辑TTL PSG 自制简谱宏 演奏 生日快乐 带音量和颤音控制](notes/24.md)|[原视频](https://www.bilibili.com/video/BV1dSTz6oEhL/)|终端与曲谱对应|
|25|[分立逻辑TTL PSG 自制简谱宏 演奏欢乐颂 带音量和颤音控制](notes/25.md)|[原视频](https://www.bilibili.com/video/BV1vQTz6xE53/)|命令和曲谱直接对应|
|26|[Discrete TTL PSG Demo 2](notes/26.md)|[原视频](https://www.bilibili.com/video/BV1FkT86rE9Q/)|曲库候选|
|27|[全球首款分立 5片TTL PSG 音准音阶测试](notes/27.md)|[原视频](https://www.bilibili.com/video/BV1sATw6eEKj/)|节奏对应脚本候选|
|28|[全国首款自制分立TTL PSG原型测试](notes/28.md)|[原视频](https://www.bilibili.com/video/BV1GtTw67Eh2/)|画面有接线文档|
