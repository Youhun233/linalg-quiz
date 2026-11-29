/* 示例数据：判断题那套（data.js）
   换成你自己的题目时，保持结构不变即可。 */
window.QB = {
  meta: {
    title: '示例题库',
    subtitle: '2 个章节 · 4 道题',
    source: '模板示例',
  },
  chapters: ['第一章 示例', '第二章 示例'],

  questions: [
    {
      id: 'j1',
      no: 1,
      type: 'judge',
      stem: '若 A 是可逆矩阵，则 A 的转置 A^{T} 也可逆。',
      answer: true,
      answerText: '√ 正确',
      topics: ['逆矩阵'],
      chapters: ['第一章 示例'],
      note: '(A^{T})^{-1} = (A^{-1})^{T}，所以可逆性在转置下保持。',
    },
    {
      id: 'j2',
      no: 2,
      type: 'judge',
      stem: '两个可逆矩阵之和一定可逆。',
      answer: false,
      answerText: '× 错误',
      topics: ['逆矩阵'],
      chapters: ['第一章 示例'],
      note: '反例：A = E，B = −E，A + B = O 不可逆。',
    },
    {
      id: 'j3',
      no: 3,
      type: 'judge',
      stem: '方阵 A 可对角化的充要条件是 A 有 n 个线性无关的特征向量。',
      answer: true,
      answerText: '√ 正确',
      topics: ['对角化'],
      chapters: ['第二章 示例'],
      note: '这 n 个特征向量拼成可逆矩阵 P，使 P^{-1}AP 为对角阵。',
    },
    {
      id: 'j4',
      no: 4,
      type: 'judge',
      stem: '实对称矩阵一定可以正交对角化。',
      answer: true,
      answerText: '√ 正确',
      topics: ['对称矩阵'],
      chapters: ['第二章 示例'],
      note: '实对称矩阵的特征值都是实数，且不同特征值的特征向量正交。',
    },
  ],

  knowledge: [
    {
      name: '逆矩阵',
      chapter: '第一章 示例',
      oneliner: '若存在 B 使 AB = BA = E，则称 A 可逆，B 记作 A^{-1}。',
      theorems: [
        'A 可逆 ⇔ |A| ≠ 0',
        'A^{-1} = A^{*}/|A|（伴随矩阵法）',
        '(AB)^{-1} = B^{-1}A^{-1}',
      ],
      pitfalls: ['两个可逆矩阵之和不一定可逆', 'A+B 可逆不代表 A、B 各自可逆'],
      prereq: [],
      next: ['对角化'],
    },
    {
      name: '对角化',
      chapter: '第二章 示例',
      oneliner: '存在可逆 P 使 P^{-1}AP 为对角阵，称 A 可对角化。',
      theorems: [
        'A 可对角化 ⇔ A 有 n 个线性无关的特征向量',
        'n 个互异特征值 ⇒ 可对角化',
        '实对称矩阵必可正交对角化',
      ],
      pitfalls: ['重特征值不一定不可对角化，要看特征向量个数'],
      prereq: ['逆矩阵'],
      next: [],
    },
  ],
};