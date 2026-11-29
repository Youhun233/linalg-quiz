/* 离线自测：用 Node 跑前端渲染逻辑，检查所有题干与词条都能正确转成 HTML。 */
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const noop = () => {};
const fakeEl = () => ({
  classList: { add: noop, remove: noop, toggle: noop, contains: () => false },
  appendChild: noop, addEventListener: noop, style: {}, dataset: {},
  querySelector: () => null, querySelectorAll: () => [], innerHTML: '', textContent: '',
});

global.window = {};
global.document = {
  addEventListener: noop,
  querySelector: () => null,
  querySelectorAll: () => [],
  getElementById: () => null,
  createElement: fakeEl,
};
global.localStorage = { getItem: () => null, setItem: noop };
global.confirm = () => false;

eval(fs.readFileSync(path.join(root, 'web/data.js'), 'utf8'));
eval(fs.readFileSync(path.join(root, 'web/app.js'), 'utf8'));

const api = window.__QB_DEBUG;
const data = window.QB;
let fail = 0;

function check(label, text) {
  const html = api.render(text);
  if (/\^\{|_\{|\{M:/.test(html)) {
    console.log('  FAIL 未转换:', label, '->', html.slice(0, 70));
    fail++;
    return html;
  }
  if (/undefined|null/.test(html) && !/undefined|null/.test(text)) {
    console.log('  WARN 可疑输出:', label, '->', html.slice(0, 70));
  }
  return html;
}

console.log('题库', data.questions.length, '道，词条', data.knowledge.length, '条');
for (const q of data.questions) check('Q' + q.no, q.stem);
for (const e of data.knowledge) {
  check('KB:' + e.name, e.oneliner);
  for (const t of e.theorems) check('KB:' + e.name, t);
  for (const t of e.pitfalls) check('KB:' + e.name, t);
}

console.log('\n--- 渲染样例 Q8 ---');
console.log(api.render(data.questions[7].stem));
console.log('\n--- 渲染样例 Q12 ---');
console.log(api.render(data.questions[11].stem));
console.log('\n--- 渲染样例 词条：逆矩阵 ---');
const inv = data.knowledge.find(e => e.name === '逆矩阵');
console.log(api.render(inv.theorems[1]));

console.log('\n' + (fail ? '存在 ' + fail + ' 个渲染问题' : '全部渲染正常 ✓'));
process.exit(fail ? 1 : 0);