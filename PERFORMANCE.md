# PDFTextGuard 迭代与性能记录

从 v0.1.6 开始，完全同位且逐行向下、同行向右、间距均大于 0.02 点的页面可直接证明位置唯一。其他情况仍检查空间索引。批量测试在默认模式之后复跑启用复用的相同清单，记录单次墙钟耗时。两次都写 42 份报告，校验全部字节相等。计时包含进程启动与读写，17 对完全重复，仅描述此工作负载。[原始记录](verification/batch-benchmark-results.json)

每个版本每组样本在同机同一 Node.js 环境先预热一次，再按轮次交替顺序运行 9 次。计时覆盖进程启动、两份输入读取、PDF 检查与 JSON 输出。每次都验证退出码为 0、用字对齐数和语义比较数与预期一致。v0.0.12 起以 v0.0.11 为基线，两组样本的中位耗时各允许至多增加 10%。[前五版计时](verification/history/benchmark-v0.0.5.json) · [当前版对照](verification/benchmark-results.json)

| 版本 | 本轮修改 | 单页 300 字形中位耗时 | 48 页 14,400 字形中位耗时 |
| --- | --- | ---: | ---: |
| v0.0.1 | 保留的起点 | 176.30 ms | 987.33 ms |
| v0.0.2 | 共享字体和已用 CID 缓存，延迟生成诊断 | 176.84 ms | 272.94 ms |
| v0.0.3 | 嵌套 Form XObject 和输入流缓存 | 180.89 ms | 279.42 ms |
| v0.0.4 | 页面旋转和裁切坐标归一化 | 178.28 ms | 284.83 ms |
| v0.0.5 | 可选的唯一位置配对，收窄位置索引查询 | 180.01 ms | 279.72 ms |

48 页样本由两份既有 PDFKit 导出构造。每份 PDF 的 48 页各有独立的压缩内容流，共用同一个嵌入字体对象。两份文件实际使用了不同的字体子集。最终版在这组样本上比首版耗时减少 **71.7%**，约为 **3.53 倍速度**。共享字体的多页样本适合测重复解析开销，这组结果不代表所有 PDF 的收益。

自 v0.1.2 起，以 Liberation Sans 2.1.5 重制的样本构造两组工作负载，旧版 CLI 与当前 CLI 均使用本轮相同的输入；上表记录早期样本上的历史测量。

逐轮命令行结果保存在 `verification/history/`。最新 ZIP 解压后可复跑 [smoke.cjs](verification/smoke.cjs) 和 [verify_reference.py](verification/verify_reference.py)。后者用 pypdf 核对对象和偏移，用 PDFium 核对指定样本的像素和文字。

在源码工作区复跑五版本性能测试。`dist` 需要对应五个版本的 CJS。

```powershell
python .\verification\benchmark_fixtures.py
node .\verification\benchmark.cjs v0.0.1 v0.0.2 v0.0.3 v0.0.4 v0.0.5
```

比较结果输出到 `.work/benchmark/comparison.json`。

本版另测一次 20 组报价单批次。它循环运行正常压缩导出、受控错映射和加密对照，保存逐组 JSON 与 Markdown。计时覆盖批量进程启动、比较和报告写入。[本机批量测量](verification/batch-benchmark-results.json)

```sh
node verification/batch_benchmark.cjs batch-benchmark-results.json
```

### v0.1.5 的两次计时

[首次计时](verification/history/v0.1.5-initial-timing.json)单页中位数为 325.22 与 361.68 ms，增加 11.21%，超过 10% 阈值。保留同一个 CLI 和相同输入，重新执行完整的两组交替计时。第二次单页为 360.18 与 368.18 ms，48 页为 561.84 与 599.20 ms，均在阈值内。首次超限和复测结果均保留，不将波动解释为性能提升。

## v0.2.0 同机复测

单页和 48 页任务在 v0.0.11、v0.2.0 及候选版之间交替计时，各 9 次。v0.0.11 继续用于原有 10% 检查。另用同一个批量适配器运行 v0.2.0 和本版 CLI，各比较 20 对重复与 20 对不同的候选文件，两组均启用复用。排除版本号和新增空字段后，逐组 JSON 必须一致。批量耗时是一次端到端观测，包含进程启动和报告写入。结果见[验收回执](verification/acceptance-results.json)的 batchComparison 字段。
