# PDFTextGuard v0.3.1

在 CI 中比较同一源文档的两次 PDF 导出。页面看起来一样时，复制或搜索的文字仍可能变化。PDFTextGuard 对齐两版实际绘制的字形，比较对应的 ToUnicode 映射与受支持的 ActualText 替代文字，并报告页码、字体对象、规则或内容流位置。

核心库和 CLI 用 MoonBit 编写。[读取 PDF](pdf_input.mbt) → [对齐字形](alignment.mbt) → [比较替代文字](actual_text.mbt) → [汇总结果](compare.mbt) → [命令行](cmd/pdftextguard/main.mbt)。JS 是编译目标，Node.js 运行 CLI。Python 脚本负责构建、生成对照样本和独立验证。直接接入库可参考 [MoonBit 示例](examples/moonbit-consumer/README.md)。

在仓库根目录用 rc3 与 Node.js 运行 `moon test --target js`，首次需联网获取依赖。[独立公共 API 测试](acceptance_test.mbt)覆盖真实回归、分页、位置对齐和嵌入字体。主分支另含[字体许可和清单测试](font_audit_test.mbt)，逐一核对 54 份 PDF 的摘要、嵌入字体和无法判定的原因，也检查旧版字体的 GPLv2 与字体例外。此入口无需安装 Python 或 PDFKit。

评审一页纸汇总本版下载、真实导出对照、错误定位和 MoonBit 复跑步骤。[评审一页纸](REVIEW.md) · [GitHub 演示包](https://github.com/WeiR-h/pdftextguard/releases/download/v0.3.1/PDFTextGuard-v0.3.1.zip) · [Mooncakes](https://mooncakes.io/docs/WeiR-h/pdftextguard@0.3.1/)

## v0.3.1 评审入口

**本版更新**　使用 rc3 的 zlib 解码器，保留按 PDF 对象计算的解压上限，验证字体与核心库声明。源码 CI 在 Linux、Windows、macOS 上检查 JS 目标。

**发票示例**　默认检测可唯一配对的替代文字。发票末位看起来都是 6，PDF 内声明的替代文字却从 6 变为 8。维护者可在一份报告里区分绘制字形、字体映射和替代文字，定位到解压内容流中的具体字节。

从下方链接下载演示 ZIP，在全新解压目录中运行。完整演示首次安装生成器需要联网，推荐使用 Node.js 24.13.0。只运行原有离线样例可直接跳到[两分钟试用](#两分钟试用)。

```sh
npm ci --ignore-scripts --prefix verification/pdfkit
node verification/review.cjs
```

完整演示会先核对 CLI、验证脚本和许可清单摘要，再复现 PDFKit 版本回归、报价单和发票对照。它在临时目录重新生成四份发票，对照发行时的文件指纹并调用当前 CLI。独立提取部分显示发行记录，按下文步骤可在本机重新测量。


- **看一次真实回归**。解压运行包，执行 `node verification/demo.cjs`。应看到换子集通过、PDFKit 范围数错误和加密输入无法确认。
- **查一次字体来源**。运行 `python scripts/font_origin.py verification/fixtures/quote-classic.pdf`。核对 224 次绘制、解压后的字体流 SHA-256 及上游 TTF 与许可的独立指纹。
- **从 MoonBit 接入**。使用 [独立工程](examples/moonbit-consumer/README.md) 安装 Mooncakes 0.3.1，复用基线检查多个候选。
- **复核分发内容**。按下文的双包检查命令，把两个公开 ZIP 与本版源码逐项比较。[独立复核回执](verification/reference-results.json) · [发布验证记录](verification/acceptance-results.json)

## 默认检查 ActualText

检查器比较两份文件中可唯一对齐的单层内联 /Span。每段限同一页面内容流、单个绘制字符串、唯一的 /ActualText 属性。支持 1 至 256 字节的可打印 ASCII 和带 BOM 的 UTF-16BE 字符串。命名属性、表单内替换、跨流、嵌套、多绘制段、只有一侧带标记和未知编码均保守返回 2。这里检查的是内容流声明，未覆盖完整的结构树或阅读顺序。

变化时，actual_text_changed 的两侧 actual_text 字段给出 Unicode 码点和解压后字符串的半开字节区间，含定界符。ToUnicode 证据保留在原字段。每次替代文字变化按该段首个字形计一次，如同一位置的映射也改变，显示两项原因且只计一次。任一页无法确认时保留其他页证据，整份文档返回 2。

## 发票编号的替代文字

同一张发票显示 `INV-2026`。在 PDFKit 0.18.0 中，用单层 `Span` 把末位的 `/ActualText` 从 `6` 改成 `8`。两次导出的页面像素、嵌入字体流、ToUnicode 各自相同。固定版本的 PDFium 提取 `INV-2028`，pypdf 仍提取 `INV-2026`。这是控制变量实验，不能据此推断任意阅读器的复制行为。

从源码复跑时，先按下方[从源码构建与复跑](#从源码构建与复跑)准备工具并运行 `pwsh -NoProfile -File scripts/build.ps1 -Test`，生成 CLI。下载并解压的运行包已含 CLI。随后在根目录用 Node.js 24.13.0 和 Python 3.12 复跑以下命令。生成器使用项目已核验的 Liberation Sans 2.1.5，临时创建四份 PDF。运行结果见[发行回执的 invoiceEvidence](verification/acceptance-results.json)。

```sh
npm ci --ignore-scripts --prefix verification/pdfkit
python -m pip install -r verification/requirements.txt
python verification/invoice_demo.py
```

## 两分钟试用

下载并解压 v0.3.1 演示包，在解压目录运行 `node verification/demo.cjs`。三组样本依次展示正常换子集、真实 PDFKit 回归和范围外输入。[演示包](https://github.com/WeiR-h/pdftextguard/releases/download/v0.3.1/PDFTextGuard-v0.3.1.zip) · [SHA-256](https://github.com/WeiR-h/pdftextguard/releases/download/v0.3.1/SHA256SUMS)

在本目录运行。已构建的命令只需 Node.js 22.3 或更新版本，本机验证使用 Node.js 24.13.0。

运行 `node verification/quote_demo.cjs` 复跑两页中英报价单。正常压缩导出通过。受控样本使第 2 页的“合计”被提取为“台计”，同时保持两页像素相同。加密对照返回无法确认。[观看报价单字幕演示](https://github.com/WeiR-h/pdftextguard/releases/download/v0.2.0/PDFTextGuard-v0.2.0-demo.mp4)。[样本生成和许可](verification/pdfbox/README.md)

```sh
node dist/pdftextguard-v0.3.1.cjs --version

# 同一内容用不同字体子集绘制。预期 0，300 个字形成功对齐。
node dist/pdftextguard-v0.3.1.cjs check verification/fixtures/pdfkit-0.18.0-300.pdf verification/fixtures/subset-reordered.pdf

# 文件仍能正常显示，但首个字符的复制结果从 ! 变成 Z。预期 1。
node dist/pdftextguard-v0.3.1.cjs check verification/fixtures/pdfkit-0.18.0-300.pdf verification/fixtures/wrong-unicode.pdf --json

# 已确认只有绘制顺序变化时，按唯一位置检查映射。这个例子仍会报告一处回归。
node dist/pdftextguard-v0.3.1.cjs check verification/fixtures/pdfkit-0.18.0-300.pdf verification/fixtures/draws-reordered-wrong.pdf --json --align-by-position
```

CLI 在本地离线比较两份 PDF。MoonBit 提供 `check(baseline : Bytes, candidate : Bytes) -> Report` 和 `check_by_position`。默认要求绘制顺序一致。选择 `--align-by-position` 后，只在所有字形均能按形状和位置唯一配对时继续。JSON 的 `position_aligned_pages` 记录用这种方法重新配对的页数。

| 退出码 | JSON `outcome` | CI 含义 |
| --- | --- | --- |
| `0` | `pass` | 覆盖范围内的用字成功对齐，未发现回归。 |
| `1` | `regression` | 对齐成立，候选出现已用映射变化、缺失或 CMap 语法问题。 |
| `2` | `inconclusive` | 覆盖不完整，包括基线无可靠映射、PDF 结构错误、超出范围及无法可靠对齐。 |

`--json` 输出一份标有 `schema_version: 1` 的 JSON。`aligned_glyphs` 是成功配对的实际绘制次数，`compared_glyphs` 是实际完成语义比较的次数。语法错误中可报告前者，受影响字形的语义比较不计入后者。报告显示最多 80 条诊断，额外条数记在 `diagnostics_omitted`。如有任何无法覆盖的页面，最终退出码为 `2`，已发现的问题仍保留。

`page_results` 按页码排序。每一项包含 `page`、`outcome`、`aligned_glyphs`、`compared_glyphs`、`mismatched_occurrences` 和去重后的 `diagnostic_codes`。页级结论可为 `pass`、`regression`、`inconclusive` 或 `no_text`。明细截断后，页级计数和原因仍完整。文件打不开或页数不同时，数组为空，查看文档级诊断。

映射诊断的 `baseline` 和 `candidate` 分别给出页码、绘制操作、码值、CID、GID、字体与 CMap 对象，以及 Unicode 标量和规则位置。对象带编号和代数。`rule.decoded_offset` 至 `rule.decoded_end` 为解压后 CMap 流的半开字节范围。`value_offset` 进一步指向具体值。嵌套表单用 `form_path` 给出每一层 `Do` 的资源名、对象和偏移。`origin_x/y` 保留原 PDF 页坐标，`display_origin_x/y` 在发生归一化时另报相对有效裁切区域左下角的显示坐标。页码从 1 开始，偏移和数组索引从 0 开始。

```sh
node dist/pdftextguard-v0.3.1.cjs check baseline.pdf candidate.pdf --json --markdown-report "核对报告.md"
```

这条命令同时输出 JSON 和 Markdown。Markdown 记录实际读入文件的 SHA-256，以及页码、字体和 ToUnicode 对象、解码后规则字节范围、两版 Unicode 值或无法确认的原因。目标应是所在目录已经存在的新文件。目标已存在或写入失败时，输出侧别为 `report` 的 `input_error` 并返回 `2`。

## 接入 PDF 导出 CI

把门禁步骤接在你的两版导出之后。使用 `WeiR-h/pdftextguard@v0.3.1` 并传入 `baseline` 和 `candidate`。Action 校验同版本发布包的 SHA-256，然后在运行器上比较两份本地文件。它提供 `report-path`、`outcome` 和 `exit-code`。设置 `markdown-report: 'true'` 后，也提供 `markdown-path`。退出码 `1` 或 `2` 会阻断任务，模板仍会上传已生成的报告。[GitHub Actions 模板](examples/pdf-export-gate.yml)

## 批量检查 PDF 导出

发行包内的示例清单包含通过、回归、无法确认各一组。在解压目录运行。

```sh
node verification/suite.cjs examples/quote-pairs.json suite-reports --markdown
```

清单使用 UTF-8 JSON，结构如下。

```json
{
  "schema_version": 1,
  "pairs": [
    {"id": "invoice", "baseline": "before/invoice.pdf", "candidate": "after/invoice.pdf"}
  ]
}
```

每组 `id` 唯一。相对 PDF 路径从清单所在目录起算，也可使用绝对路径。输出目录须是尚未创建的新路径。检查按清单顺序运行，逐组 JSON 沿用单对报告格式，`summary.json` 列出受影响页和文档级原因。加 `--markdown` 同时生成逐组 `pair-*.md` 和 `summary.md`。有无法确认的输入时返回 `2`，其余情况有回归返回 `1`，全部通过返回 `0`。报价单样例的汇总退出码是 `2`，三个报告都会保存。清单或写入出错时在标准错误中说明原因，汇总 JSON 在全批完成后写出。

在 Action 中用 `pairs-file` 传入清单，作为单对参数 `baseline` 和 `candidate` 的替代。一次安装即可复用同一发行包检查所有 PDF。作业摘要列出受影响的组别和页码。报告目录创建后立即通过 `report-dir` 返回，供调用方在任务失败时上传。发生执行错误时保留已完成的逐组报告。目录仍可写时，`execution-error.json` 记录失败阶段、清单项和已完成组数。全批完成后，`report-path` 指向汇总 JSON，`markdown-path` 在启用 Markdown 时指向汇总 Markdown。[批量 Action 模板](examples/pdf-export-suite.yml) · [报价单清单](examples/quote-pairs.json)

## 支持范围

- 适用于同源、页序稳定的导出。处理横排 `Type0 / Identity-H / CIDFontType2`，读取嵌入静态 TrueType 的 `glyf` 轮廓。支持显式 `CIDToGIDMap` 和 `Identity`。
- MoonBit 经 pdflite 读取传统交叉引用、页面树和对象，逐流追踪 `Tj`、`TJ` 及两种引号绘制操作。单次保存的文档还支持未压缩或单层 `FlateDecode` 的交叉引用流和对象流。交叉引用流支持 QPDF 12.4.1 写出的 `Predictor 12`（PNG Up），要求列宽等于索引项宽度，且每行长度和过滤器类型均符合声明。支持继承资源和多条内容流，流边界应落在完整操作之间。
- 用字按页面位置、字形轮廓与度量配对。支持嵌套 Form XObject 的局部资源和矩阵，以及 90°、180° 和 270° 等合法页面旋转。轮廓解析保留曲线控制点和复合字形结构，跳过字形编号和 hint 指令。对象号、字体资源别名、子集名前缀及 ToUnicode 值不参与对齐。比较采用约 0.01 点的数值容差，重叠或无法唯一配对的字形返回无法确认。
- 严格读取 `codespacerange`、`bfchar` 和 `bfrange` 两种形式，检查声明数量、重复映射及 UTF-16BE 序列。合法的未用字映射变化不会报回归。语法错误另行报告。Unicode 值按原始标量比较，保留连字的多标量映射及补充平面字符。
- 超出覆盖时按退出码 `2` 处理。典型情况包括加密、增量保存、混合交叉引用、带预测器的对象流、采用其他预测器的交叉引用流、批注或交互表单、循环或外部 Form、软蒙版、内联图像、无法可靠配对的替代文字、自定义编码、简单字体、CFF、垂排以及不可对齐的排版变化。为避免阅读器差异，两版的 `UserUnit` 必须一致。上限包括每份 32 MiB、50,000 个对象、128 页和 100,000 次文本绘制。

检查范围是文字绘制操作和显式映射。整页渲染、裁切后的可见性、阅读顺序、可访问性和作者原意需要各自的验证。PDFium 仅用作独立验证，命令运行时不需要安装 PDFium。几何规则参考 [ISO 32000-1 §7.7.3、§8.10](https://opensource.adobe.com/dc-acrobat-sdk-docs/standards/pdfstandards/pdf/PDF32000_2008.pdf)。

## 实际验证

| 场景 | 观察结果 |
| --- | --- |
| PDFKit #1659 的两个真实版本 | `0.17.2` 用 300 个不同字形，CMap 声明 1 个范围、实际 2 个。`0.18.0` 是 2/2。两份像素相同，PDFium 提取不同。200 个不同字形和重复 300 次 A 的对照正常。 |
| 同源导出更换实际字体子集 | 两份嵌入 FontFile2 散列不同，首个字形 GID 从 1 变为 300。像素和复制文本均相同，检查器对齐 300 个字形、零误报。 |
| 换子集并控制性改错一个映射 | 像素相同，PDFium 的首字符从 `!` 变为 `Z`。检查器报告恰好一处变化，双方内容流操作和 CMap 字节位置由 pypdf 独立核对。 |
| 范围外和保守对齐 | 重叠字形、位置变动、`ActualText` 及加密输入均返回无法确认。更换对象编号和子集前缀、未用映射变化和显式 CID 到 GID 重编码均通过。 |
| 嵌套表单、旋转和绘制重排 | 独立验证确认测试对中的像素一致，并复核两层表单调用的字节位置。保守模式拒绝画序变化，选择按位置后可以发现同位置的错映射。 |
| PDFBox 3.0.4 的两种真实保存方式 | PDFium 渲染与提取一致，PDFTextGuard 对齐并检查 38 次绘制。受控变体只把 `!` 映射为 `Z`，像素保持一致，报告定位到一条规则。 |
| QPDF 12.4.1 转存为压缩交叉引用流 | 正常转存对齐并检查 300 次绘制。同样转存已含受控错映射的 PDF，仍定位到一处 `!` 到 `Z`，两份页面像素相同。列宽、行长度和行过滤器异常的三个对照都返回 `2`。 |
| 两页中英报价单 | 正常导出逐页通过，合计比对 224 次字形绘制。受控错映射仅影响第 2 页一个字，PDFium 和 pypdf 核对了像素、文字与对象位置。 |

见 [CLI 验收回执](verification/cli-results.json)、[PDFium 和 pypdf 独立回执](verification/reference-results.json)及 [PDFKit 问题 #1659](https://github.com/foliojs/pdfkit/issues/1659)。真实双版本样本使用未经修改的 PDFKit 包。重新编号子集和改错映射是用于归因的受控变体。

首版到 `v0.0.5`，48 页共享字体样本的端到端中位耗时从 987.33 ms 降至 279.72 ms。本版以 `v0.0.11` 为基线，核对单页和 48 页样本的中位耗时。[性能记录与复跑](PERFORMANCE.md)

## 安装 MoonBit 库

在你的 MoonBit 项目中添加本版模块，使用 JavaScript 后端运行。

```sh
moon add WeiR-h/pdftextguard@0.3.1
```

在 MoonBit 中直接调用 `check` 即可获取结构化报告。独立示例从 Mooncakes 安装本版，并用七组 PDF 展示三种返回结果，再读取实际随附字体的元数据、两份字体清单和一组四次复用基线的对照报告。[可运行的 MoonBit 示例](examples/moonbit-consumer/README.md) · [Mooncakes API 文档](https://mooncakes.io/docs/WeiR-h/pdftextguard@0.3.1/)

`moon package` 生成的本地源包也可用 `verification/moonbit_consumer_test.py --package` 在临时工程验证，与同版 CLI 核对 14 份基础报告，涵盖七组 PDF、一个 TTF、两份清单及四次复用基线的比较。增加 `--invoices` 后连同四次发票比较共核对 18 份报告，依次检查通过、变化、单侧缺失和再次通过。另对照本地 Action 批处理的逐组输出，验证调用间不共享可变结果。托管 CI 启用发票检查，在临时目录用锁文件安装 PDFKit 并禁用安装脚本。公开安装验收用同一脚本的 `--registry` 模式。

## 批量复用与内存上限

在 `node verification/suite.cjs examples/quote-pairs.json suite-reports --markdown` 末尾追加 `--reuse-identical` 可开启单次运行内的重复对照复用。对同路径的两份文件重新分块读取，核对与上次实际受检内容一致的 SHA-256 后才复用。输入发生变化时重新比较。最多保留 8 组序列化报告，每组最多 512 KiB，读取缓冲区 64 KiB。默认逐组独立执行。输出目录必须不存在。

[本版对照结果](verification/batch-benchmark-results.json)包含 20 组中 17 次重复的专门测试，逐字节核对两次输出的 42 份文件。无重复输入时不预期获得同等收益。

## MoonBit 中复用同一基线

```mbt
let prepared = @guard.prepare_baseline(baseline)
let first = prepared.check(export_a)
let second = prepared.check(export_b, align_by_position=true)
```

`PreparedBaseline` 仅解析一次基线。每次检查独立返回 `Report`，候选错误不影响后续检查。调用期间保留基线的已解析页面和字体，处理完同一批次后即可释放。基线本身无法解析时，每次检查仍返回无法确认。独立示例支持 `--series` 和 `--pdf-fonts`。

## 多来源文档回归对照

安装 `verification/requirements.txt` 的依赖后运行 `python verification/mixed_exports_test.py`。脚本临时组合真实 PDFKit 和 PDFBox 的导出，生成 7 份三页测试文档。正常换子集和未使用的资源均应通过，两个故障同时出现时分别定位到第 1 页的 CMap 范围数错误和第 3 页的“合计”错映射。缺少第二个字体流时保留第 1 页的清单，整体返回无法确认。组合文档是受控测试，不随包额外分发。

## 追踪 PDF 中实际绘制的字体

```sh
node dist/pdftextguard-v0.3.1.cjs pdf-fonts verification/fixtures/quote-classic.pdf
python scripts/font_origin.py verification/fixtures/quote-classic.pdf
```

第一条命令调用 MoonBit `inspect_pdf_fonts(bytes)`，按解压后的 FontFile2 对象汇总使用页码、次数、首个字体引用、字节数、SHA-256 和元数据状态。`distinct_gids` 按字体流记录实际绘制的不同 GID 数。重复 300 个 A 只有 1 个 GID。两页报价单合计 224 次绘制，字体流为 18 0 R。子集缺少名称表时 `metadata_status` 为 `unavailable`。只覆盖支持范围内实际绘制的文字，排除未使用的资源。清单完整返回 0，有阻断、没有用字或超过 128 个字体流返回 2。映射是否正确需另跑 `check`。

第二条命令核对本仓库受审样本的完整 PDF 和解压字体指纹，再查上游文件及许可证哈希。只在双重匹配时返回 0。自有 PDF 可使用第一条命令收集证据，来源未知时第二条命令返回 2。程序不会根据字体名称或子集指纹推断授权。清单的 50 份样本由 pypdf 独立提取，另有两份加密和两份损坏的交叉引用对照不参与来源匹配。

## 54 份样本的两种核查

在解压目录运行 `python verification/inventory_matrix.py`，对全部 54 份 PDF 执行 MoonBit 用字跟踪。40 份能够完整跟踪并匹配来源。另 14 份包含加密、增量保存、错误交叉引用、递归表单、ActualText 等对照，按设计返回无法确认。每版发布前检查这 14 份输入的状态和具体原因，写入验收回执的 `inventoryMatrix`。

`font_matrix.py` 独立检查文件中嵌入的字体对象，可以读取部分不支持绘制跟踪的样本。它核验 50 份文件的子集指纹，不能替代用字覆盖判断。

## 双平台发行核对

在 v0.3.1 源码根目录运行，使用 Python 3.12。下载 [GitHub 运行包](https://github.com/WeiR-h/pdftextguard/releases/download/v0.3.1/PDFTextGuard-v0.3.1.zip) 和 [Mooncakes 源包](https://download.mooncakes.io/user/WeiR-h/pdftextguard/0.3.1.zip) 至仓库外的同一目录。以下示例假定两个压缩包位于当前目录的上一级。

```sh
python scripts/check_distributions.py ../PDFTextGuard-v0.3.1.zip ../0.3.1.zip
python scripts/upstream_check.py
python -m pip install -r verification/requirements.txt
python verification/font_matrix.py
```

第一条命令离线比较已下载的两份 ZIP 与当前源代码中的许可清单、公共实现、验证回执和 CLI 摘要。第二条联网读取 6 份上游材料，直接对照当前使用的 TTF、作者、许可、旧版文件和修正材料。历史字体只在内存中校验。最后两条用于独立提取 50 份样本中的 FontFile2 并核对 6 种解压指纹。对照中含刻意构造的异常交叉引用，pypdf 可能输出解析警告。结果以命令退出码为准。

## 字体元数据与发布核对

检查随附的实际 TrueType 文件，读取版本、家族、版权、许可描述和许可 URL 等名称表记录。

```sh
node ./dist/pdftextguard-v0.3.1.cjs font-info verification/assets/LiberationSans-Regular.ttf
python scripts/license_audit.py --metadata dist/pdftextguard-v0.3.1.cjs
```

第一条命令输出 JSON，`name_id` 对应 TrueType 名称表 ID，保留平台、编码、语言和原始值。只要能读取相关 Unicode 记录就返回 0，缺失、损坏或不支持的输入返回 2。库 API 为 `inspect_font_metadata(Bytes)`。名称表中的原始声明须和对应上游许可共同核对。

第二条命令验证当前发布资产清单，并用 MoonBit 从实际 TTF 读取名称表核对版本及许可声明。打包前后检验 72 份锁定文件、54 份 PDF、历史许可与原始源包；公开 Release 及 Mooncakes 源包复跑使用同一脚本。Git 属性要求 Windows 与 Linux 检出保留锁定文件的原始字节。增加非预期字体、更换同名许可或改动受锁样本都会导致验证失败。

## 从源码构建与复跑

构建环境使用 PowerShell 7、Python 3.12 和 Node.js 24.13.0。按 MoonBit 官方指南安装工具链。确保 python、pwsh、node 和 moon 在 PATH 中，运行 `moon version --all` 确认 `moonc` 达到 `1.0.0-rc3`。本版发布验证固定使用 `moon 0.1.20261218` 和 `moonc v1.0.0-rc3+59b6157b9`。[官方安装指南](https://www.moonbitlang.com/download/) · [源码检查、构建和测试](https://github.com/WeiR-h/pdftextguard/actions/workflows/source-verify.yml)

本版使用 rc3 中的实验包 `moonbitlang/core/compress/zlib`，由解码器直接执行字节预算。发布时必须核对同一编译器的核心库 NOTICE。构建脚本按依赖锁校验 Mooncakes 源包。在新工具链中首次运行 `./scripts/build.ps1 -Test` 需要联网，脚本通过 `moon update` 缓存版本元数据，并校验两份依赖 ZIP。此后可用同一工具链运行 `./scripts/build.ps1 -Test -Offline`。已安装的 `moon` 不在 PATH 时，传入 `-Moon <moon 可执行文件路径>`。[依赖锁](scripts/mooncakes-lock.json)

```powershell
moon version --all
.\scripts\build.ps1 -Test
node .\verification\smoke.cjs
```

在普通模块目录运行 `moon check --target js --deny-warn` 和 `moon fmt --check . cmd/pdftextguard` 可复现源码规范检查。锁定构建只把本项目列为工作区成员。pdflite 与 moonbitlang/x 从 `.work/.mooncakes` 读取，保留原始源码。检查、测试、构建和独立示例均启用 `--deny-warn`。若更换依赖后发现缓存有额外文件，请将 `.work/.mooncakes` 移出后重新运行构建。

构建脚本需要 Python。重新生成样本和验证图像与文本还需 npm 与下列 Python 依赖。可用 [requirements.txt](verification/requirements.txt) 在测试环境安装固定版本。

当前 PDFKit、PDFBox、QPDF 及衍生样本已使用上游 Liberation Sans 2.1.5 重新生成。随附 TTF 与 OFL-1.1 许可取自同一官方发行包，50 份相关 PDF 与独立的 4 份报价单对照均列入字体及样本哈希锁。早期 1.07.4 字体适用的 GPLv2 和字体例外原文、对应源码与历史文件指纹已经补齐。[字体和样本锁](verification/assets/license-lock.json) · [历史许可更正](verification/assets/legacy-liberation/README.md)

```powershell
npm ci --prefix .\verification\pdfkit --ignore-scripts
node .\verification\pdfkit\generate.cjs
python .\verification\mutate_fixtures.py
python .\verification\geometry_fixtures.py
node .\verification\smoke.cjs
python .\verification\verify_reference.py
```

如需重建随仓库提供的 QPDF 样本，运行 `python verification/qpdf/generate_fixtures.py <QPDF-12.4.1-可执行文件路径>`。正常样本和错映射样本都由 QPDF 转存。其中错映射来自预先构造的输入 PDF。[QPDF 12.4.1](https://github.com/qpdf/qpdf/releases/tag/v12.4.1) · [样本来源与散列](verification/fixtures/qpdf.json)

准备发行版时，同步模块、CLI、独立示例和更新记录的版本。先安装 Python 验证工具和锁定的 PDFKit 依赖，再运行以下命令。它执行源码构建、MoonBit 测试、CLI 和库示例复跑、独立 PDF 核对及两组性能测试，再打包绑定相同 SHA-256 的证据。

```powershell
python -m pip install -r verification/requirements.txt
npm ci --ignore-scripts --prefix verification/pdfkit
python scripts/verify_release.py
```

工具链未在 PATH 时可加 `--moon <moon 可执行文件路径>`，依赖源包、PDFKit 和 v0.0.11、v0.2.0 两个基线 CLI 均已缓存时可加 `--offline`。[版本更新记录](CHANGELOG.md) · [本版验证回执](verification/acceptance-results.json)

若要在本地重制报价单字幕演示，验证完成后运行 `python verification/render_demo.py --font <LXGWWenKai-Regular.ttf> --ffmpeg <FFmpeg 可执行文件路径>`，再运行 `python scripts/package_release.py`。

查看 [第三方组件及许可](THIRD_PARTY.md)。
