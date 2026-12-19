# 从 MoonBit 调用 PDFTextGuard

这是独立的 MoonBit 项目。它通过 Mooncakes 安装清单中固定的模块版本。用 JavaScript 后端和 Node.js 运行。示例读取两份本地 PDF，直接调用 `@guard.check`，输出同一份结构化报告。

使用 `moonc 1.0.0-rc1` 或更新版本和 Node.js 22.3 或更新版本。从 PDFTextGuard 源码或发行 ZIP 的顶层进入示例目录，以下命令可在 Windows PowerShell 或 Bash 运行。[MoonBit 安装指南](https://www.moonbitlang.com/download/)

```sh
cd examples/moonbit-consumer
moon run --target js . -- ../../verification/fixtures/pdfkit-0.18.0-300.pdf ../../verification/fixtures/subset-reordered.pdf
```

在同一示例目录读取随附 TrueType 字体的版本、版权和许可声明。

```sh
moon run --target js . -- --font-info ../../verification/assets/LiberationSans-Regular.ttf
```

将第二个路径的文件名换成下表所列样本可复跑其他结果。JSON 的 `exit_code` 为库返回的结果。集成方也可读取 `outcome` 和 `diagnostics`。

| 候选 | 结果 |
| --- | --- |
| `subset-reordered.pdf` | `0`。更换字体子集后成功对齐 300 次绘制。 |
| `pdfkit-0.17.2-300.pdf` | `1`。第 1 页 CMap 声明 1 个范围，实际有 2 个。 |
| `qpdf-wrong-unicode.pdf` | `1`。转存后仍定位到预置的 `!` 到 `Z` 错映射。 |
| `encrypted.pdf` | `2`。加密输入无法确认。 |

两页报价单可用下面的命令复跑。报告的 `page_results` 会标记第 2 页回归，并给出一处映射变化。

```sh
moon run --target js . -- ../../verification/fixtures/quote-classic.pdf ../../verification/fixtures/quote-wrong-unicode.pdf
```

## 一份基线，多次比较

```sh
moon run --target js . -- --series ../../verification/fixtures/quote-classic.pdf ../../verification/fixtures/quote-compressed.pdf ../../verification/fixtures/quote-wrong-unicode.pdf ../../verification/fixtures/quote-encrypted.pdf
moon run --target js . -- --pdf-fonts ../../verification/fixtures/quote-classic.pdf
```

第一条命令只准备一次基线，按顺序得到通过、回归和无法确认。进程返回最大的退出码 2。第二条命令输出两页共 224 次绘制的字体清单。清单覆盖范围和上游来源核对详见主文档。

## 发票回归复跑

在项目根目录按 README 安装锁定的 PDFKit 和 Python 依赖。在独立工程中，`--series` 接收一份基线与多个候选。以下命令先生成发票，再从公开包核对普通调用、基线复用、CLI 和批处理输出。将最后一行工具路径替换成本地可执行文件的完整路径。

```sh
node verification/invoices.cjs ../pdftextguard-invoices
cd examples/moonbit-consumer
moon run --target js . -- --series ../../../pdftextguard-invoices/baseline.pdf ../../../pdftextguard-invoices/same.pdf ../../../pdftextguard-invoices/changed.pdf ../../../pdftextguard-invoices/unmarked.pdf
cd ../..
python verification/moonbit_consumer_test.py --invoices --registry --moon /path/to/moon
```

发票输出目录必须尚不存在。示例按顺序返回 0、1、2，批量退出码为 2。
