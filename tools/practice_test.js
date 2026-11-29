/* 刷题模式的数据池自测：各种筛选组合应能取到题，且计数正确。 */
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
eval(fs.readFileSync(path.join(root, 'web/scan_data.js'), 'utf8'));
eval(fs.readFileSync(path.join(root, 'web/app.js'), 'utf8'));

const api = window.__QB_DEBUG;
const judgeCount = window.QB.questions.length;
const scanCount = window.SCAN.questions.length;

const cases = [
  [{ source: 'all' }, judgeCount + scanCount, '全部'],
  [{ source: 'judge' }, judgeCount, '仅判断题'],
  [{ source: 'scan' }, scanCount, '仅张宇'],
  [{ source: 'judge', type: 'judge' }, judgeCount, '判断题型'],
  [{ source: 'scan', type: '选择' }, window.SCAN.questions.filter(q => q.type === '选择').length, '张宇选择题'],
  [{ source: 'scan', type: '填空' }, window.SCAN.questions.filter(q => q.type === '填空').length, '张宇填空题'],
  [{ source: 'scan', scope: 'lec:2' }, window.SCAN.questions.filter(q => q.lec === 2).length, '第2讲'],
  [{ source: 'judge', scope: 'ch:行列式' }, window.QB.questions.filter(q => q.chapters.includes('行列式')).length, '行列式章'],
  [{ source: 'all', type: '选择' }, window.SCAN.questions.filter(q => q.type === '选择').length, '全部里的选择题'],
];

let fail = 0;
for (const [opts, expect, label] of cases) {
  const got = api.buildItems(opts).length;
  const ok = got === expect;
  if (!ok) fail++;
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${label}: ${got}${ok ? '' : ' (期望 ' + expect + ')'}`);
}

// 空筛选不应崩溃
const empty = api.buildItems({ source: 'judge', type: '选择' });
console.log(`${empty.length === 0 ? 'PASS' : 'FAIL'}  判断题里筛选择题 -> ${empty.length}（应为 0）`);
if (empty.length !== 0) fail++;

console.log(fail ? `\n${fail} 项未通过` : '\n刷题数据池全部正常 ✓');
process.exit(fail ? 1 : 0);