# Turing6502 · 分立 TTL CPU 研究

这个仓库用于研究用 74 系列逻辑、ROM、寄存器和 RAM 实现处理器、微码控制与时序电路。主分支保留 [Turing6502 上游](https://github.com/Turing6502/Turing6502) 的原始文件和历史，收录中文视频笔记、可行性分析和可重复的软件检查。[上游原说明](docs/upstream/README.md) 单独保存。

**[Chiptune 分支](https://github.com/denjhang/Turing6502/tree/Chiptune)** 把相同的 ROM 查表思路用于音乐芯片。包含 28 条实物演示分析、分段相位累加示例、Namco WSG 数字模型和 MB-102 面包板研究。

## 先从哪一项读起

|问题|材料|能核对的内容|
|---|---|---|
|怎样把逻辑写进 ROM|[121 集中文笔记](docs/course/目录.md) · [Word 版](docs/course/DrMattRegan.docx)|17 个专题、带时间码的原视频、关键画面和对应代码版本|
|视频比开源仓库多讲了什么|[逐项评估](docs/course/逐项评估.md) · [七个仓库复现报告](研究报告.md)|从继电器、SAP1、6502 到 ZX Spectrum，逐项区分原理、软件结果和硬件证据|
|一张表能否取代 CPU|[图灵机和 ZX 48K](docs/course/ZX48.md) · [交互计算器](docs/course/计算器.html)|输入状态数、单片容量、输出位宽、时序与片数如何相互制约|
|怎样验算|[软件核查记录](docs/course/results.txt) · [原始版本及哈希](manifest.csv) · [检查脚本](analysis/check.py)|核对 TuringSAP1 输出、视频状态机周期和 SAP6502 指令行为|

![第 012 集的规则存储器和寄存器](docs/course/插图/ZX-846.png)

[第 012 集](docs/course/逐集/012.md) 展示了控制规则与寄存器的分工。ROM 提供固定映射，寄存器保留上一拍的结果。反馈经过多少级逻辑、在什么时刻锁存，决定了电路能按多快的时钟工作。

## 复查方法

下载仓库后，在浏览器打开 [暗色 HTML 目录](docs/course/目录.html)。正文和插图可离线阅读，时间码指向 [Dr Matt Regan 原频道](https://www.youtube.com/@DrMattRegan)的视频。HTML 由 Python 3.10 以上运行 `python tools/docs.py` 生成。另有 [121 条视频清单](docs/course/catalog.csv)和[媒体校验记录](docs/course/media-checks.csv)。

软件复测使用 Windows、Python 3 与 Visual Studio C++ Build Tools。按 [manifest.csv](manifest.csv) 中的提交和 SHA-256 核对七份 ZIP，保存到清单指定路径。将外层档案展开到 `src/`，内层工程展开到 `projects/<仓库名>-main/`。使用 [check.cmd](analysis/check.cmd) 运行，或在 VS x64 开发者命令提示符中执行 `python analysis/check.py`。上游 main 会变动，重新下载的 ZIP 需要核对哈希。原下载包、完整视频、字幕和生成的可执行文件不随仓库发布。

## 新的 TTL CPU 实验如何记录

每个实验同时保留逻辑来源、状态表、位宽、时钟、输入向量、预期输出、失败样例和复测方式。软件模型、带延迟的器件仿真和实物测试分别标注。实物结论需列明具体 HC、HCT、LS 型号、电源、时序余量及测量条件。能播放示例程序不等于指令集、标志位、总线和中断均已兼容。
