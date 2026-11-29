/* 测量图片加载耗时：直连本地 vs 走隧道，分别取几张不同大小的图。 */
const base = process.argv[2] || 'https://janet-die-recipes-organisms.trycloudflare.com';
const paths = [
  '/assets/scan/lec1/lec1_1.1.jpg',          // 题干图 ~40KB
  '/assets/scan/answers_q/ans_6.15.jpg',     // 解析图 ~50KB
  '/assets/scan/answers_q/ans_3.8.jpg',      // 解析图 ~350KB
  '/assets/scan/answers/lec3_p25.jpg',       // 整讲页 ~320KB
];

(async () => {
  for (const p of paths) {
    const t0 = Date.now();
    try {
      const r = await fetch(base + p);
      const buf = Buffer.from(await r.arrayBuffer());
      const ms = Date.now() - t0;
      const kb = buf.length / 1024;
      console.log(`${p.padEnd(42)} ${String(Math.round(kb)).padStart(4)} KB  ${String(ms).padStart(5)} ms  ${(kb / (ms / 1000)).toFixed(0)} KB/s`);
    } catch (e) {
      console.log(`${p.padEnd(42)} FAIL ${e.message}`);
    }
  }
})();