/* 线上检查：确认前端文件已更新到位。 */
const base = process.argv[2] || 'https://janet-die-recipes-organisms.trycloudflare.com';

(async () => {
  const checks = [
    ['/app.js', ['sol-line', 'pfb-sol'], ["map(line => '<p>'"]],
    ['/style.css', ['.sol-line', '.pfb-sol'], []],
    ['/scan_data.js', ['solution'], []],
  ];
  for (const [path, want, ban] of checks) {
    try {
      const r = await fetch(base + path);
      const t = await r.text();
      const ok = want.map(w => (t.includes(w) ? '+' + w : '-' + w)).join(' ');
      const bad = ban.filter(b => t.includes(b)).map(b => 'still:' + b).join(' ');
      console.log(`${path.padEnd(16)} ${r.status}  ${Math.round(t.length / 1024)}KB  ${ok} ${bad}`.trim());
    } catch (e) {
      console.log(path, 'FAIL', e.message);
    }
  }
})();