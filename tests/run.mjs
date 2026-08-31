/* 测试入口: 逐套跑, 统计断言, 失败即非零退出（CI/部署前门禁用） */
const suites = [
  ["eras(年代门控)", "./eras.test.mjs"],
  ["smoke2(批注显影/echo)", "./smoke2.test.mjs"],
  ["roads(路名过滤)", "./roads.test.mjs"],
  ["narr(导览配音)", "./narr.test.mjs"],
  ["switch(换代淡入/预载)", "./switch.test.mjs"],
  ["landing(落点/自托管)", "./landing.test.mjs"],
];

let total = 0, failed = 0, suiteFailed = 0;
for (const [name, file] of suites) {
  const asserts = [];
  const ok = (cond, msg) => {
    total++;
    if (cond) asserts.push(`  ✓ ${msg}`);
    else { failed++; asserts.push(`  ✗ ${msg}`); }
  };
  process.stdout.write(`\n■ ${name}\n`);
  try {
    const { run } = await import(file);
    await run(ok);
  } catch (e) {
    suiteFailed++;
    failed++;
    asserts.push(`  ✗ 套件异常: ${e.stack || e}`);
  }
  asserts.forEach(l => process.stdout.write(l + "\n"));
}
console.log(`\n═══ ${total} 断言, ${failed} 失败${suiteFailed ? `, ${suiteFailed} 套件崩溃` : ""} ═══`);
process.exit(failed ? 1 : 0);
