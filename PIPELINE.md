# 题库导入流水线手册

把一份 PDF 题库（电子版或扫描版）变成可刷题的网站数据，全流程说明。

---

## 一、先判断这份 PDF 是哪种

```bash
python tools/pipeline.py probe 书.pdf
```

输出里的 `scanned` 字段：

| 结果 | 类型 | 走哪条流程 |
|---|---|---|
| `scanned: false` | 电子排版（有文字层） | **流程 A** |
| `scanned: true` | 扫描件（纯图片） | **流程 B** |

> 判断依据是「整页可提取字符数 < 20」。扫描件没有文字层，只能靠图像。

---

## 二、流程 A：电子排版 PDF（全自动）

```bash
python tools/pipeline.py build \
  --questions 题目.pdf 答案.pdf \
  --answers   答案卷.pdf \
  --out data/questions.json
```

做四件事：

1. **解码字体**——很多中文 PDF 用的是剥掉 cmap 的子集字体，直接取文字是乱码。
   `tools/glyphmatch.py` 把每个字形的轮廓点做成指纹，与系统原版字体（SimHei / SimSun 等）比对，
   反查出 Unicode（约 2.8 万个字形，1 秒建好索引，之后有缓存）。
2. **还原数学符号**——Type1 字体程序的明文段里带 `/Encoding` 数组
   （`dup 106 /bar put`），`tools/fontenc.py` 据此把 `|`、`≠`、`∈` 等还原。
3. **还原上下标**——按正文字号与基线偏移判断（实测 12pt 正文 / 8pt 上标、抬高 4.3pt）。
4. **切题 + 配对答案**——`tools/segment.py` 切题，`tools/answers.py` 按题号挂答案，
   题号体系不一致时自动退化为按顺序对齐并标记 `position_aligned`。

**这一步不需要人参与**，产出直接能用。

---

## 三、流程 B：扫描件（半自动，需要模型判读）

扫描件没法 OCR 出可靠的数学排版，所以**题目正文保留原图**，只让模型负责"切哪里"和"写解析"。

### B1. 切题干

```bash
# ① 生成带编号的行块预览图（每页一张）
python tools/scan_build.py preview 4,5,6,7

# ② 看预览图，写出每道题的「页号 / 起始块 / 结束块」
#    填进 tools/make_manifest.py 的 Q 表

# ③ 按 manifest 批量裁切 + 增强 + 跨页拼接
python tools/scan_build.py build
```

产物：`assets/scan/lec{N}/lec{N}_{题号}.jpg`（1600px 宽、灰度、约 30KB/题）。

> **模型在这里做什么**：读预览图，判断「第 31 块是 3.9 的题干」。
> 纯几何特征（缩进、字块宽度、行间距）实测准确率只有 60–80%，会静默错位，
> 所以保留这一步人工/模型确认。

### B2. 切答案

答案页的版式是「题号 答案 解 …」，题号行相对正文缩进。

```bash
# ① 生成带刻度的标尺图（每页 1% 一格）
python tools/answer_ruler.py all

# ② 读标尺，记下每题「题号行」落在几成高度
#    填进 tools/answer_snap.py 的 MARKS 表：{ "3.8": (25, 73.0) }
#    （25 = 第 25 页，73.0 = 页面高度的 73%）

# ③ 吸附并裁切
python tools/answer_snap.py
```

裁切逻辑：从标记高度**向上**找最近的空白行，保证从题首行上方切入，
不会切掉题号、也不会粘进上一题；跨页时跳过页眉与章节横幅。

产物：`assets/scan/answers_q/ans_{题号}.jpg`

### B3. 转录解析为文字（推荐，体积小 200 倍）

在 `tools/scan_solutions.py` 里按题号写：

```python
"3.8": [
    "记 A = [α_{1},α_{2},α_{3},α_{4}]，由",
    "|A| = {M:1,1,1,1|1,−1,1,−1|1,2,4,8|1,3,9,27} = −48 ≠ 0，",
    "知 α_{1},…,α_{4} 线性无关。",
],
```

**记号约定**（前端会自动渲染）：

| 写法 | 渲染成 |
|---|---|
| `x^{2}` | x 的平方（上标） |
| `a_{13}` | a 下标 13 |
| `{M:1,2\|3,4}` | 2×2 矩阵，`\|` 分行，`,` 分列 |
| `1/3`（在矩阵单元格里） | 上下结构的真分数 |

> **模型在这里做什么**：读答案页整图，把文字和公式转成上面的记号。
> 这一步是"让 AI 理解数学"，不是 OCR——所以矩阵留图、文字转写，各取所长。

### B4. 打知识点标签

在 `tools/make_manifest.py` 的每道题里填 `tags`，与知识库词条同名即可双向关联。

### B5. 生成站点数据

```bash
python tools/build_scan_js.py     # → scan_data.js
python tools/build_site.py        # → data.js（判断题那套）
```

---

## 四、本地预览

```bash
python tools/serve.py . 8123
# 浏览器打开 http://127.0.0.1:8123
```

`serve.py` 比 `python -m http.server` 多做了两件事：给图片加 `immutable` 长缓存、
给文本加 gzip（`scan_data.js` 44KB → 3.4KB）。

也可以直接双击 `index.html`（数据都是 `.js`，`file://` 下能跑）。

---

## 五、发布

```bash
git add -A && git commit -m "更新题库" && git push
```

GitHub Pages 会在 1 分钟左右自动重新发布。

---

## 六、工具清单

| 文件 | 作用 | 谁来做 |
|---|---|---|
| `pdfmini.py` | 零依赖 PDF 解析（对象流/字体/文本矩阵） | 自动 |
| `glyphmatch.py` | 字形指纹反查丢失的 Unicode | 自动 |
| `fontenc.py` | Type1 字形名 → 字符 | 自动 |
| `pdfio.py` | 版面数据结构、页眉页脚清理、双栏重排 | 自动 |
| `segment.py` | 切题（题号/选项/续行/小题） | 自动 |
| `answers.py` | 答案解析与题号配对 | 自动 |
| `cropscan.py` | 扫描页解码、行投影切块、高清增强 | 自动 |
| `scan_build.py` | 按 manifest 批量切题干 | manifest 靠模型 |
| `answer_ruler.py` | 生成带刻度的标尺图 | 自动 |
| `answer_snap.py` | 按标记高度吸附裁切答案 | 标记靠模型 |
| `scan_solutions.py` | 解析文字（人工整理） | 模型转录 |
| `build_scan_js.py` | 打包前端数据 | 自动 |
| `serve.py` | 本地预览服务器 | 自动 |
| `pageimage.py` | 把 PDF 页重建成图片（文字+手写），供核对 | 自动 |

---

## 七、已知边界

1. **公式不能全自动**：矩阵、分式在扫描件里没有文字层，OCR 不可靠。
   本项目的取舍是——题干用原图裁片（零误差），解析转文字（渲染可控），
   需要时用「对照原图」看原件。
2. **切点需要判读**：标尺读数由模型完成，不是像素启发式；
   因为几何特征在不同页面不一致，错位又是静默的。
3. **每本新书要重填两张表**：`make_manifest.py` 的题号-块号表、
   `answer_snap.py` 的题号-高度表。其余流程完全复用。

---

## 八、下次加一本新书的最短路径

```
1. pipeline.py probe  → 看是电子版还是扫描版
2. 扫描版：scan_build.py preview → 填 manifest → scan_build.py build
3. 答案：answer_ruler.py → 读数填 MARKS → answer_snap.py
4. 解析：写 scan_solutions.py
5. build_scan_js.py → 本地 serve.py 预览 → git push
```

把 PDF 丢给模型，说「按 PIPELINE.md 加一本」，它就能照着跑。