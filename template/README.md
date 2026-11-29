# 复习网站模板

一套纯静态的刷题站：题库筛选、单题练习、答案速查、知识库、错题本、本地进度。
**不用服务器、不用框架、不用联网**，双击 `index.html` 就能跑。

改两处就能换成你的课程。

---

## 快速开始

```bash
# 1. 复制一份
cp -r template ../我的课程

# 2. 改配置
#    编辑 config.js：标题、来源名称

# 3. 换题目
#    编辑 data.js（文字题）、scan_data.js（图片题）

# 4. 看效果
python -m http.server 8000    # 或直接双击 index.html
```

---

## 两个数据文件

### `data.js` —— 文字题（判断题/选择题/填空）

```js
window.QB = {
  chapters: ['第一章', '第二章'],
  questions: [{
    id: 'j1', no: 1, type: 'judge',
    stem: '若 A 可逆，则 A^{T} 也可逆。',      // 支持 ^{} _{} {M:} 记号
    answer: true,                              // true / false
    answerText: '√ 正确',
    topics: ['逆矩阵'], chapters: ['第一章'], note: '解析文字',
  }],
  knowledge: [{                                // 知识库词条
    name: '逆矩阵', chapter: '第一章',
    oneliner: '一句话定义',
    theorems: ['定理 1', '定理 2'],
    pitfalls: ['易错点'],
    prereq: [], next: ['对角化'],
  }],
};
```

### `scan_data.js` —— 图片题（习题册扫描件）

题干用图片（原书裁片），解析用文字：

```js
window.SCAN = {
  lectures: [{ id: 1, name: '第1讲', pages: 'p1–p2', chapter: '第一章', count: 2 }],
  questions: [{
    id: 'zy-1.1', lec: 1, no: '1.1', type: '选择',
    img: 'assets/demo/q1.svg', w: 900, h: 150, page: 1,   // 题干图
    answer: { kind: 'choice', letter: 'B' },              // 选择题
    solution: ['解析第一行', '{M:1,2|3,4} = −2'],           // 文字解析
  }, {
    id: 'zy-1.2', lec: 1, no: '1.2', type: '计算',
    img: 'assets/demo/q2.svg', answer: { kind: 'open', short: '2' },
    solution: ['...'],
  }],
};
```

`answer` 两种形态：

| 形态 | 用途 | 界面表现 |
|---|---|---|
| `{ kind:'choice', letter:'B' }` | 选择题 | 点 A/B/C/D 立即判分 |
| `{ kind:'open', short:'2' }` | 填空/计算/证明 | 点「看答案」展开解析 |

---

## 数学记号

解析和题干里可以直接写：

| 写法 | 效果 |
|---|---|
| `x^{2}` | 上标 |
| `a_{13}` | 下标 |
| `{M:1,2\|3,4}` | 2×2 矩阵（`\|` 分行，`,` 分列） |
| `1/3` | 在矩阵单元格里会排成上下结构的分数 |

---

## 功能一览

- **题库**：搜索、按来源/章节/题型/状态筛选，阅读进度条
- **刷题**：单题模式，答完立刻判分，答对 1 秒自动下一题，可跳过
- **答案**：80 题式的速查表，按讲次分组
- **知识库**：定理/公式级词条，可关联到题目
- **错题本**：自动收集做错的题，支持重做
- **进度**：存在浏览器 `localStorage`，换设备不同步

---

## 部署

纯静态，任何静态托管都行：

- **GitHub Pages**：推到仓库，Settings → Pages → 选分支根目录
- **Netlify**：把文件夹拖到 app.netlify.com/drop
- **本机**：`python -m http.server`

---

## 文件说明

| 文件 | 作用 |
|---|---|
| `index.html` | 页面骨架（一般不用改） |
| `app.js` | 全部逻辑（一般不用改） |
| `style.css` | 样式（想换配色改这里） |
| `config.js` | **标题与来源名称** |
| `data.js` | **文字题数据** |
| `scan_data.js` | **图片题数据** |
| `assets/` | 图片资源 |

---

## 从 PDF 自动生成题库

本项目还带一整套「PDF → 题库」流水线（字体反查、切题、切答案、解析转录），
见上级目录的 `PIPELINE.md`。