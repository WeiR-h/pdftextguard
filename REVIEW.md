# PDFTextGuard v0.3.1 评审一页纸

**PDF 生成器升级后，页面仍然一样，复制和搜索的字可能已经变了。** PDFTextGuard 面向维护 PDF 导出流程的工程师。它比较同一源文档的两次导出，在 CI 中识别文字层回归并给出可在 PDF 内复核的定位。

## 评审建议

在解压后的 GitHub 运行包中，用 Node.js 24.13.0 运行以下两条命令。第一条下载锁定的 PDFKit 依赖，第二条核对本版文件并重建发票案例。

```sh
npm ci --ignore-scripts --prefix verification/pdfkit
node verification/review.cjs
```

**先看真实问题**　PDFKit 0.17.2 的范围数声明与实际内容不同。检查器追溯到 ToUnicode 规则。

**再看两个受控对照**　报价单改动字体映射。发票保持字体映射不变，仅改动替代文字，报告返回 `actual_text_changed`，显示第 1 页的 `U+0036 → U+0038` 及原始值所在字节。两者都能明确归因。单边缺少标记时返回 `2`。本例中 PDFium 提取的末位发生变化，pypdf 保持原读数。[独立提取复跑](README.md#发票编号的替代文字)

**验证复用和边界**　[库示例](examples/moonbit-consumer/README.md)复用一次基线并连续比较四份导出。[性能记录](PERFORMANCE.md)分开说明 20 对重复与不同输入，另有[验收回执](verification/acceptance-results.json)提供双版本实测值。

## 离线复现原有样例

解压 v0.3.1 演示包，用 Node.js 22.3 或更新版本运行 `node verification/quote_demo.cjs`。命令给出中英报价单的通过、回归、无法确认三种结果。再运行 `node verification/demo.cjs` 看 PDFKit 的真实上游回归。[报价单演示视频](https://github.com/WeiR-h/pdftextguard/releases/download/v0.2.0/PDFTextGuard-v0.2.0-demo.mp4)。[演示包](https://github.com/WeiR-h/pdftextguard/releases/download/v0.3.1/PDFTextGuard-v0.3.1.zip) · [ZIP 校验值](https://github.com/WeiR-h/pdftextguard/releases/download/v0.3.1/SHA256SUMS)

| 对照 | 独立参考 | 门禁证据 |
| --- | --- | --- |
| 中英报价单 · PDFBox 两种保存 | 两页像素与文字一致 | `0`。逐页通过，检查 224 次绘制 |
| 中英报价单 · 受控错映射 | 两页像素一致，PDFium 和 pypdf 都提取出“台计”代替“合计” | `1`。第 2 页，字体 `6 0 R`，ToUnicode `13 0 R`，规则字节 `[720, 740)` |
| 中英报价单 · 加密对照 | pypdf 确认文件加密 | `2`。无法确认，交给调用方复核 |
| PDFKit 0.18.0 与 0.17.2 · 真实导出 | 像素一致，提取文字不同 | `1`。第 1 页 CMap 声明 1 个范围，实际 2 个 |

[报价单样本来源](verification/fixtures/quote.json) · [PDFKit #1659](https://github.com/foliojs/pdfkit/issues/1659) · [独立复核](verification/reference-results.json)

运行 `python verification/inventory_matrix.py` 可逐个核对全部样本。40 份清单匹配，14 份受限输入给出具体原因。独立的 PDF 对象提取可核实其中 50 份内嵌字体数据。

## 核对字体来源与历史补正

十一月的旧发行包将 Liberation Sans 1.07.4 配上了错误的许可。历史 18 个 Release 已附更正，原始 ZIP 保留。旧字体对应的 GPLv2、字体例外、作者和源文件见[历史补正材料](verification/assets/legacy-liberation/README.md)。当前唯一单独分发的 TTF 为 Liberation Sans 2.1.5。中英报价单嵌入霞鹜文楷 1.510 子集，两种当前字体均附各自的 OFL 文本。

下载两个平台的包后，按 [README](README.md#双平台发行核对) 离线比对，也可运行 `python scripts/upstream_check.py` 在线核对上游。项目自有代码采用 MIT，依赖及样本另见[第三方说明](THIRD_PARTY.md)。

## 复核内嵌字体

在解压目录运行 `python scripts/font_origin.py verification/fixtures/quote-classic.pdf`。检查报告中两页共 224 次绘制、FontFile2 对象 18 0 R、名称表信息缺失，以及通过双重哈希查到的霞鹜文楷 1.510 来源。实际子集指纹与完整上游 TTF 指纹分开报告。

## 核心实现与工程取舍

MoonBit 负责 PDF 结构检查、字形轮廓与位置配对、CMap 语法和语义比较。匹配时使用实际画出的字形，允许字体子集重新编号。诊断保留页码、码值、字体及 CMap 对象、解压后的字节范围。单次保存的交叉引用流和对象流共用解压预算。加密、增量保存及无法可靠配对时返回 `2`，交给调用方复核。

GitHub Action 提供 JSON 与可选 Markdown，阻断回归和无法确认的结果。MoonBit 独立示例直接调用发布库，比较七组 PDF、一个 TTF、两份内嵌字体清单与四次复用基线的结果，另核对四次发票比较，共 18 份报告。[CI 模板](examples/pdf-export-gate.yml) · [公开复跑](https://github.com/WeiR-h/pdftextguard/actions/workflows/release-replay.yml) · [MoonBit 示例](examples/moonbit-consumer/README.md) · [Mooncakes v0.3.1](https://mooncakes.io/docs/WeiR-h/pdftextguard@0.3.1/)

使用 `font-info` 读取实际 TTF 名称表中的版本、版权及许可声明。上游 Liberation Sans 2.1.5 与同一发行包中的 OFL 文本已逐字节核对，50 份相关 PDF 重新生成；历史 1.07.4 的 GPLv2、字体例外与源码均已补齐。发布前后以 72 份文件的清单校验实际分发内容。[字体与样本锁](verification/assets/license-lock.json) · [历史许可更正](verification/assets/legacy-liberation/README.md)

源码 CI 固定 `moonc v1.0.0-rc3+59b6157b9`，在 Linux、Windows 和 macOS 检查 MoonBit 库和 CLI 的格式及编译警告，运行 JS 目标测试。Linux 还按锁定源码构建，复跑 CLI、发票和独立 MoonBit 示例。[源码 CI](https://github.com/WeiR-h/pdftextguard/actions/workflows/source-verify.yml) · [本版验证回执](verification/acceptance-results.json)

批量门禁在作业摘要列出组别、页码和原因。第二组进程异常或报告写入失败时，第一组的 JSON 与 Markdown 仍可取回。[报价单批量清单](examples/quote-pairs.json) · [工作流模板](examples/pdf-export-suite.yml)

AI 辅助实现、生成对照、整理文档及排查测试失败。发布前复跑 CLI、MoonBit 示例及独立阅读器，回执绑定当前可执行文件的散列。[本版验证回执](verification/acceptance-results.json) · [更新记录](CHANGELOG.md) · [性能测量](PERFORMANCE.md) · [样本和依赖许可](THIRD_PARTY.md) · [v0.0.8 历史演示](https://github.com/WeiR-h/pdftextguard/releases/tag/v0.0.8)
