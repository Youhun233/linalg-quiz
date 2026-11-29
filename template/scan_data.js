/* 示例数据：图片题库（scan_data.js）
   题干是图片（原书裁片或截图），解析是文字。
   换课程时把 img 换成你的图片路径即可。 */
window.SCAN = {
  meta: {
    title: '示例习题册',
    subtitle: '2 讲 · 2 题 · 题干为图片',
    source: '模板示例',
    note: '题干是图片，解析是文字，二者互不干扰。',
    choiceCount: 1,
  },

  lectures: [
    { id: 1, name: '第1讲 示例', pages: 'p1–p2', chapter: '第一章 示例', count: 2 },
  ],

  questions: [
    {
      id: 'zy-1.1',
      lec: 1,
      no: '1.1',
      type: '选择',
      img: 'assets/demo/q1.svg',
      w: 900,
      h: 150,
      page: 1,
      tags: ['逆矩阵'],
      spans: 1,
      answer: { kind: 'choice', letter: 'B' },
      solution: [
        '因为 A 可逆，两边左乘 A^{-1} 得 X = A^{-1}B。',
        '由 |A| = 2 ≠ 0，故 A 可逆，选 (B)。',
      ],
    },
    {
      id: 'zy-1.2',
      lec: 1,
      no: '1.2',
      type: '计算',
      img: 'assets/demo/q2.svg',
      w: 900,
      h: 150,
      page: 2,
      tags: ['行列式'],
      spans: 1,
      answer: { kind: 'open', short: '2' },
      solution: [
        '按第一行展开：',
        '{M:1,2|3,4} = 1×4 − 2×3 = −2，',
        '取绝对值得 |A| = 2。',
        '【注】示例解析支持矩阵 {M:1,2|3,4}、分数 1/2、上下标 x^{2}。',
      ],
    },
  ],
};