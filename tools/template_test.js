/* 模板自检：示例数据能否被前端引擎正确加载与渲染。 */
const fs = require('fs');
const path = require('path');

const dir = path.resolve(__dirname, '..', 'template');
const noop = () => {};
const fakeEl = () => ({
  classList: { add: noop, remove: noop, toggle: noop, contains: () => false },
  appendChild: noop, addEventListener: noop, style: {}, dataset: {},
  querySelector: () => null, querySelectorAll: () => [], innerHTML: '', textContent: '',
});
global.window = {};
global.document = {
  addEventListener: noop, querySelector: () => null, querySelectorAll: () => [],
  getElementById: () => null, createElement: fakeEl,
};
global.localStorage = { getItem: () => null, setItem: noop };

for (const f of ['config.js', 'data.js', 'scan_data.js', 'app.js']) {
  eval(fs.readFileSync(path.join(dir, f), 'utf8'));
}

const S = window.SITE;
const D = window.QB;
const Q = window.SCAN;
const render = window.__QB_DEBUG.render;

let bad = 0;
for (const q of Q.questions) {
  for (const line of q.solution || []) {
    const html = render(line);
    if (/\^\{|_\{|\{M:/.test(html)) { bad++; console.log('未渲染', q.no, line.slice(0, 30)); }
  }
}
for (const q of D.questions) {
  const html = render(q.stem);
  if (/\^\{|_\{|\{M:/.test(html)) { bad++; console.log('未渲染', q.no, q.stem.slice(0, 30)); }
}

console.log('标题      :', S.title);
console.log('来源      :', S.sources.map(s => s.key + '=' + s.label).join(', '));
console.log('判断题    :', D.questions.length, '道 | 词条', D.knowledge.length, '| 章节', D.chapters.length);
console.log('图片题    :', Q.questions.length, '道 | 讲次', Q.lectures.length);
console.log('矩阵渲染  :', render('{M:1,2|3,4}').slice(0, 70).replace(/\n/g, ''));
console.log('渲染问题  :', bad);
process.exit(bad ? 1 : 0);