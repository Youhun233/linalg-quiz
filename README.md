# 线性代数期末复习驿站

在线地址：**https://youhun233.github.io/linalg-quiz/**

92 道判断题 + 张宇《基础300题·线性代数分册》80 道习题，全部配文字解析；
31 个知识词条。纯静态、离线可用，双击 `index.html` 也能本地打开。

## 怎么自己加新题库

完整流程见 **[PIPELINE.md](PIPELINE.md)**——从 PDF 体检、切题、切答案、
转录解析到发布，每一步的命令和「哪里需要人工判读」都写清楚了。

一句话版本：

```
pipeline.py probe → scan_build.py preview/build → answer_ruler.py → answer_snap.py
→ 写 scan_solutions.py → build_scan_js.py → git push
```

## 想换一门课？用模板

**[template/](template/README.md)** 是一套去掉了本课程内容的通用站点，
只有示例数据，改两个文件就能用：

```bash
python tools/new_site.py --out ../数据结构题库 --title "数据结构期末复习"
```

然后编辑 `config.js`（标题/来源名）和 `data.js`、`scan_data.js`（题目），
双击 `index.html` 就能跑。数据结构说明见模板内的 README。

## 打开方式

直接双击 `web/index.html`（Chrome / Edge / Firefox 均可）。
数据随页面一起加载，不需要服务器、不需要联网。

## 功能

| 模块 | 说明 |
|---|---|
| 题库 | 判断题 92 + 张宇习题 80 合并为一个列表，按来源 / 范围 / 题型 / 状态筛选 |
| **刷题** | 一次一题，答完即判，自动下一题；可按题库/范围/题型/题量组合出卷 |
| 做题 | 判断题点 √/×、张宇选择题点 A/B/C/D，立即判分并展开解析 |
| 错题本 | 两套题库的错题统一收集 |
| 误触保护 | 手机返回先退标签，再返回弹确认框，不会直接退出 |
| 进度 | 顶部进度条，记录存在浏览器本地（localStorage） |
| 错题本 | 做错自动收录，可一键移出 |
| 知识库 | 31 个定理/公式级词条，按 6 章分类；含定义、核心定理、易错点、关联词条 |
| 双向跳转 | 题目里的知识点 → 词条；词条里的题目 → 定位到题库 |

## 目录

```
web/
├─ index.html   页面骨架
├─ style.css    样式（含矩阵排版）
├─ app.js       逻辑：筛选、判题、进度、知识库
└─ data.js      数据包（由构建脚本生成，勿手改）

tools/
├─ qdata.py         92 道题的题目 / 答案 / 知识点标签（权威数据源）
├─ knowledge.py     31 个知识词条
├─ build_site.py    生成 web/data.js
├─ webtest.js       用 Node 跑一遍渲染逻辑（离线自测）
│
├─ pdfmini.py       零依赖 PDF 解析器（对象流 / 字体 / 文本矩阵）
├─ ttf.py           TrueType 字体解析（字形轮廓、cmap、post）
├─ glyphmatch.py    用字形指纹反查子集字体丢失的 Unicode
├─ fontenc.py       Type1 字形名 → Unicode（含 TeX 数学符号）
├─ pdfio.py         版面数据结构、页眉页脚清理、双栏重排
├─ segment.py       切题（题号 / 选项 / 续行 / 小题 / 上下标）
├─ answers.py       答案解析与题号配对
├─ handwriting.py   手写 ✓/✗ 的几何判读
├─ pageimage.py     按坐标重建页面图像（文字 + 红笔）
├─ strips.py        按题号裁题带，供人工核对
└─ pipeline.py      命令行：probe / build
```

## 张宇习题（图片题库）

扫描件没有文字层，且数学公式转录风险高，因此**题目正文直接用原书裁片**，
AI 只负责切分与元信息（题号、题型、知识点标签），不碰题目内容。

```
tools/cropscan.py      扫描页解码（裸位图 / JPEG / JPEG2000）→ 行投影找块
                       → 按「题首块」切片 → 高清增强 → 跨页拼接
tools/block_sheet.py   逐块对照页（每行块单独裁出并编号，确定题号起止用）
tools/scan_build.py    manifest 驱动批量裁切
tools/make_manifest.py 80 题的页/块坐标表
tools/build_scan_js.py 生成 web/scan_data.js
tools/montage.py       按讲生成核对页
web/scan_data.js       图片题库元数据
web/assets/scan/       裁片（6 讲 80 题，2200px 宽，灰度 JPEG q90，约 39KB/题）
```

切点定位流程：解码 → 行投影切块 → **逐块对照页**（每块单独裁出标号）
→ 人工写出「每题起止块号」→ manifest → 批量裁切。
纯几何自动识别只能到 ~80% 准确率，且错位是静默的，所以保留人工确认这一步。

### 答案

- 答案页 p17–p42 按讲切块（26 页原图，`web/assets/scan/answers/`），点「看解析」按讲查看；
- 32 道选择题另录入答案字母（`tools/scan_answers.py`），点击 A/B/C/D 即时判分；
- 答案字母的提取方式：把答案页**左侧 32% 条带**按 4 页并排拼图，
  因为答案版式是「题号 答案 解…」，题号与答案都落在行首，一屏就能读完一页的所有答案。

讲次分界（PDF 页号）：L1 17–19、L2 20–23、L3 24–28、L4 29–34、L5 35–37、L6 38–42。

增强链：灰度 → 自适应对比度（截 0.4%）→ 压黑白去底灰 → LANCZOS → 锐化。
**不做二值化、不做 AI 超分**，保证每一笔都来自原图。

跨页题（如 1.8）自动拼接，中间用虚线标出分页位置。

## 重新构建

```bash
PY="C:/Users/youhun/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe"

# 改完题目或词条后重新生成网站数据
"$PY" tools/build_site.py

# 自测：解析器逻辑 / 渲染逻辑
"$PY" tools/selftest.py
node tools/webtest.js
```

## 源文件是怎么读出来的

两份 PDF 都没有可用的中文文字层：字体是被剥离了 cmap 的 SimHei 子集。

1. **字形指纹比对**：把嵌入字体每个字形的轮廓点坐标做哈希，与系统原版
   SimHei 的 28345 个字形逐一比对，反查 Unicode。
2. **Type1 编码还原**：从字体程序明文段解析 `/Encoding` 数组
   （`dup 106 /bar put`），还原 `|`、`≠`、`∈` 等数学符号。
3. **上下标还原**：实测正文 12pt、上标 8pt 且抬高 4.3pt，按几何关系
   输出 `^{}` / `_{}`。
4. **答卷重建**：按文字层坐标重绘页面，叠加红色手写笔迹，逐页核对。
5. **答案判读**：答案是老师手画的 ✓/✗（PDF Ink 注释），按文字末端定位后
   逐页人工核对，92 题全部确认。

## 已知偏差

- Q78 的矩阵按版面还原，若与原卷有出入以原卷为准；
- 少数矩阵中的分数按「−1/2」文本形式呈现；
- 答案以老师批改为准，个别题目命题本身可能有笔误（如第 1 题「行列试」）。