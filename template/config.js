/* ============================================================
   站点配置：换课程时，原则上只需要改这个文件
   ============================================================ */
window.SITE = {
  // 浏览器标签、页面主标题
  title: '我的复习驿站',
  // 副标题被题库统计覆盖，这里只是兜底
  subtitle: '期末复习',

  // 题库来源
  //   key   —— 必须与数据里的来源对应：判断题那套固定是 judge，
  //            图片题库（scan_data.js）固定是 scan
  //   label —— 界面上显示的名字，随便改
  sources: [
    { key: 'judge', label: '判断题' },
    { key: 'scan', label: '习题册' },
  ],
};

/* 数据结构速查
   ------------------------------------------------------------
   data.js  →  window.QB = {
     meta:      { title, subtitle, source, note }        // 可省略
     chapters:  ['第一章', '第二章', ...]                  // 章节名
     questions: [{ id, no, type:'judge', stem, answer:true/false,
                   answerText, topics:[], chapters:[], note }]
     knowledge: [{ name, chapter, oneliner, theorems:[], pitfalls:[],
                   prereq:[], next:[] }]
   }

   scan_data.js → window.SCAN = {
     meta:     { title, subtitle, source, note, choiceCount }
     lectures: [{ id, name, pages, chapter, count }]
     answers:  { 讲次id: [{ page, img, w, h }] }          // 可省略
     questions:[{ id, lec, no, type:'选择'|'填空'|'计算'|'证明',
                  img, w, h, page, tags:[], spans,
                  answer: { kind:'choice', letter:'A' }
                        | { kind:'open', short:'答案' },
                  answerImg, solution:['一行文字', '矩阵 {M:1,2|3,4}', ...] }]
   }
   ------------------------------------------------------------ */