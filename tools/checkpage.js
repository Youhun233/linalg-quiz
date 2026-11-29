/* 静态检查：index.html 与 app.js 的 id / 视图是否对得上。 */
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'web/index.html'), 'utf8');
const js = fs.readFileSync(path.join(root, 'web/app.js'), 'utf8');

const ids = new Set([...html.matchAll(/id="([^"]+)"/g)].map(m => m[1]));
// 这些 id 是 JS 动态生成的，不在静态 HTML 里
const DYNAMIC = new Set(['pExplain', 'pNext']);
const used = new Set([...js.matchAll(/\$\('#([^']+)'\)/g)].map(m => m[1]));
const missing = [...used].filter(id => !ids.has(id) && !DYNAMIC.has(id));

const views = [...html.matchAll(/data-view="([^"]+)"/g)].map(m => m[1]);
const sections = [...html.matchAll(/id="view-([^"]+)"/g)].map(m => m[1]);

const scripts = [...html.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
const noFile = scripts.filter(s => !fs.existsSync(path.join(root, 'web', s)));

console.log('HTML id 数      :', ids.size);
console.log('app.js 引用 id  :', used.size);
console.log('缺失的 id       :', missing.length ? missing : '无');
console.log('tab 视图        :', views.join(', '));
console.log('视图区块        :', sections.join(', '));
console.log('视图/tab 对齐   :', views.every(v => sections.includes(v)) ? '是' : '否');
console.log('脚本引用        :', scripts.join(', '));
console.log('脚本文件缺失    :', noFile.length ? noFile : '无');

process.exit(missing.length + noFile.length ? 1 : 0);