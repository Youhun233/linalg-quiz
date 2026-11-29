/* 线上自检：抓取公网地址，确认新版结构与关键资源。 */
const url = process.argv[2];
if (!url) { console.log('用法: node live_check.js <url>'); process.exit(1); }

(async () => {
  const checks = [
    ['/index.html', null],
    ['/app.js', null],
    ['/assets/scan/lec1/lec1_1.1.jpg', null],
  ];
  let html = '';
  for (const [path] of checks) {
    const t0 = Date.now();
    try {
      const r = await fetch(url.replace(/\/$/, '') + path, { redirect: 'follow' });
      const buf = Buffer.from(await r.arrayBuffer());
      console.log(`${path.padEnd(34)} ${r.status}  ${String(buf.length).padStart(8)} B  ${Date.now() - t0}ms`);
      if (path === '/index.html') html = buf.toString('utf8');
    } catch (e) {
      console.log(`${path.padEnd(34)} FAIL ${e.message}`);
    }
  }
  if (html) {
    const want = [
      ['线性代数期末复习驿站', '新标题'],
      ['id="exitbox"', '离开确认弹层'],
      ['id="source"', '来源筛选'],
      ['data-view="practice"', '刷题标签'],
    ];
    const ban = [['view-scan', '旧张宇独立模块'], ['data-view="scan"', '旧标签']];
    for (const [kw, label] of want) console.log(`  ${label}: ${html.includes(kw) ? 'OK' : '缺失'}`);
    for (const [kw, label] of ban) console.log(`  ${label}: ${html.includes(kw) ? '仍存在(异常)' : '已移除 OK'}`);
  }
})();