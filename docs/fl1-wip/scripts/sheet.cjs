// The mock-ups with Hebrew captions, one PNG a topic.
const { chromium } = require('playwright'); const fs = require('fs');
const img = (f, w) => `<img style="width:${w}" src="data:image/png;base64,${fs.readFileSync(f).toString('base64')}">`;
const fig = (cap, body) => `<figure><figcaption>${cap}</figcaption>${body}</figure>`;
const page = (title, body, w) => `<!doctype html><html lang="he" dir="rtl"><meta charset="utf-8"><style>
 body{margin:0;padding:24px;width:${w - 48}px;background:#f4f4f2;color:#1b1b1a;font:15px/1.5 "Noto Sans Hebrew","DejaVu Sans",Arial,sans-serif}
 h1{font-size:20px;margin:0 0 14px} figure{margin:0 0 18px} figcaption{margin:0 0 6px;font-weight:600} figcaption small{font-weight:400;color:#555}
 img{display:block;border-radius:6px;direction:ltr} .two{display:flex;gap:16px;align-items:flex-start} .two>figure{margin:0}</style><h1>${title}</h1>${body}`;
const SHEETS = {
  '1-rule-row': [1240, 'שורת התנאי: היום ואחרי', fig('היום <small>· ב-Screener: ה-✕ יורד לשורה משלו, כל שדה ברוחב 470 פיקסלים</small>', img('row-before.png', '1192px')) + fig('הצעה <small>· השדות ברוחב התוכן, ה-✕ תמיד בסוף השורה</small>', img('row-after.png', '1192px'))],
  '2-watcher': [900, 'אותה שורה בתוך Create watcher', fig('היום', img('watch-crop-before.png', '852px')) + fig('הצעה', img('watch-crop-after.png', '852px'))],
  '3-screener-header': [1240, 'כותרת ה-Screener', fig('היום <small>· שבעה פקדים, Delete אדום</small>', img('hdr-before.png', '1192px')) + fig('הצעה <small>· Rename ו-Delete בתפריט ⋯ ליד Save; Rename עדיין לפי השדה Name, ול-Delete יש Undo כמו היום</small>', img('hdr-after.png', '1192px'))],
  '4-movers': [1500, 'Movers בדף Today', '<div class="two">' + fig('היום', img('mov-before.png', '470px')) + fig('הצעה: שם התצוגה, השם המלא ו-sparkline', img('mov-after.png', '470px')) + fig('לחיצה ימנית: אותו תפריט בכל מקום', img('mov-menu.png', '470px')) + '</div>'],
  '5-settings': [1240, 'Settings <small style="font-weight:400;font-size:14px">(הנקודות הן המחשה: סעיף שיש בו שינוי מברירת המחדל)</small>', '<div class="two">' + fig('היום', img('set-before.png', '588px')) + fig('הצעה: כותרות קבוצה, אותו סדר בדיוק', img('set-after.png', '588px')) + '</div>'],
  '6-sectors': [1240, 'הלשוניות של Sectors <small style="font-weight:400;font-size:14px">(הסדר לא משתנה)</small>', fig('היום', img('sec-before.png', '1192px')) + fig('א · קווים בין הקבוצות', img('sec-lines.png', '1192px')) + fig('ב · קווים ושם לכל קבוצה', img('sec-names.png', '1192px'))],
};
(async () => {
  const b = await chromium.launch();
  await Promise.all(Object.entries(SHEETS).map(async ([name, [w, title, body]]) => {
    const p = await b.newPage({ viewport: { width: w, height: 80 }, deviceScaleFactor: 2 });
    await p.setContent(page(title, body, w)); await p.waitForTimeout(200);
    await p.screenshot({ path: `sheet-${name}.png`, fullPage: true });
  }));
  await b.close();
})();
