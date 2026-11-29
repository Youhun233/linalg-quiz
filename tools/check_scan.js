/* 校验图片题库数据完整性：答案、图片、判分字段。 */
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
global.window = {};
eval(fs.readFileSync(path.join(root, 'web/scan_data.js'), 'utf8'));
const S = window.SCAN;

let problems = [];
const choices = S.questions.filter(q => q.answer && q.answer.kind === 'choice');
const opens = S.questions.filter(q => q.answer && q.answer.kind === 'open');

for (const q of choices) {
  if (!/^[ABCD]$/.test(q.answer.letter || '')) problems.push(`题号 ${q.no} 答案字母异常: ${q.answer.letter}`);
}
for (const q of S.questions) {
  if (!fs.existsSync(path.join(root, 'web', q.img))) problems.push(`题号 ${q.no} 缺图 ${q.img}`);
}

let ansPages = 0, ansMissing = 0;
for (const lec of S.lectures) {
  const pages = S.answers[lec.id] || [];
  ansPages += pages.length;
  if (!pages.length) problems.push(`第${lec.id}讲没有答案页`);
  for (const p of pages) {
    if (!fs.existsSync(path.join(root, 'web', p.img))) { ansMissing++; problems.push(`缺答案页 ${p.img}`); }
  }
}

const imgBytes = S.questions.reduce((s, q) => s + fs.statSync(path.join(root, 'web', q.img)).size, 0);
const ansBytes = Object.values(S.answers).flat().reduce((s, p) => s + fs.statSync(path.join(root, 'web', p.img)).size, 0);

console.log(`题目 ${S.questions.length}：选择题 ${choices.length}（可判分），其他 ${opens.length}`);
console.log(`讲次 ${S.lectures.length}，答案页 ${ansPages}`);
console.log(`题干图片 ${(imgBytes / 1048576).toFixed(2)} MB，答案图片 ${(ansBytes / 1048576).toFixed(2)} MB`);
const dist = {};
choices.forEach(q => { dist[q.answer.letter] = (dist[q.answer.letter] || 0) + 1; });
console.log('选择题答案分布', dist);
console.log(problems.length ? `问题 ${problems.length} 处：\n  ` + problems.join('\n  ') : '数据完整 ✓');
process.exit(problems.length ? 1 : 0);