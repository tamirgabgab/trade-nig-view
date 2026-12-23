// The mock-ups with Hebrew captions, one PNG a topic. Second edition: the wording and the groups of the mapping.
const { chromium } = require('playwright'); const fs = require('fs');
const data = (f) => `data:image/png;base64,${fs.readFileSync('v2/' + f).toString('base64')}`;
const img = (f, w) => `<img style="width:${w}" src="${data(f)}">`;
const crop = (f, w, h, top = 0) => `<div style="width:${w}px;height:${h}px;overflow:hidden;border-radius:6px;direction:ltr"><img style="width:${w}px;margin-top:-${top}px;border-radius:0" src="${data(f)}"></div>`;
const fig = (cap, body) => `<figure><figcaption>${cap}</figcaption>${body}</figure>`;
const page = (title, body, w) => `<!doctype html><html lang="he" dir="rtl"><meta charset="utf-8"><style>
 body{margin:0;padding:24px;width:${w - 48}px;background:#f4f4f2;color:#1b1b1a;font:15px/1.5 "Noto Sans Hebrew","DejaVu Sans",Arial,sans-serif}
 h1{font-size:20px;margin:0 0 14px} figure{margin:0 0 18px} figcaption{margin:0 0 6px;font-weight:600} figcaption small{font-weight:400;color:#555}
 img{display:block;border-radius:6px;direction:ltr} .row{display:flex;gap:16px;align-items:flex-start} .row>figure{margin:0}
 .win{direction:ltr;border:1px solid #9a9a96;border-radius:8px;overflow:hidden;background:#202124;color:#e8eaed;font:12px "Segoe UI","DejaVu Sans",Arial,sans-serif}
 .bar{display:flex;align-items:center;gap:8px;height:30px;padding:0 10px} .bar b{margin-inline-start:auto;font-weight:400;letter-spacing:14px}
 .ico{width:14px;height:14px;border-radius:3px;background:#2962ff;display:inline-block}
 .tab{display:flex;align-items:center;gap:6px;width:190px;height:26px;padding:0 10px;border-radius:8px 8px 0 0;background:#35363a;overflow:hidden;white-space:nowrap}
 .url{height:30px;display:flex;align-items:center;gap:14px;padding:0 12px;background:#35363a;color:#bdc1c6} .url span{flex:1;background:#202124;border-radius:12px;padding:3px 12px}
 </style><h1>${title}</h1>${body}`;
const own = (t, f, w, h) => `<div class="win" style="width:${w}px"><div class="bar"><i class="ico"></i><span>${t}</span><b>–□✕</b></div>${crop(f, w, h)}</div>`;
const tab = (t, f, w, h) => `<div class="win" style="width:${w}px"><div class="bar" style="align-items:flex-end;padding-top:4px"><div class="tab"><i class="ico"></i><span>${t}</span></div><div class="tab" style="background:none;width:90px">Mail</div><div class="tab" style="background:none;width:90px">News</div><b style="align-self:center">–□✕</b></div><div class="url">←&nbsp;&nbsp;→&nbsp;&nbsp;⟳<span>localhost:5173/#/chart</span></div>${crop(f, w, h)}</div>`;
const S = {
  '1-rule-row': [1240, 'שורת התנאי ב-Screener', fig('היום <small>· ה-✕ של השורה הראשונה יורד לשורה משלו, וכל רשימה ברוחב 470 פיקסלים</small>', img('row-before.png', '1192px')) + fig('הצעה <small>· הרשימות ברוחב התוכן, ה-✕ תמיד בקצה השורה, והתיבה אומרת מה היא עושה: stays true until</small>', img('row-after.png', '1192px'))],
  '2-watcher': [1000, 'אותה שורה בתוך Create watcher', '<div class="row">' + fig('היום', img('watch-before.png', '468px')) + fig('הצעה', img('watch-after.png', '468px')) + '</div>'],
  '3-screener-header': [1240, 'כותרת ה-Screener', fig('היום, מסך חדש <small>· שבעה פקדים, ו-Delete אדום גם כשאין מה למחוק</small>', img('hdr-before0.png', '1192px')) + fig('הצעה, מסך שמור <small>· Rename ו-Delete עוברים לתפריט ⋯ ליד Save screen. אותן פעולות כמו היום, ול-Delete יש Undo</small>', img('hdr-after.png', '1192px'))],
  '4-movers-menu': [1500, 'Movers בדף Today, והתפריט של סימול', '<div class="row">' + fig('היום', img('mov-before.png', '470px')) + fig('הצעה: שם אחד לכל סימול, השם המלא וקו קטן', img('mov-after.png', '470px')) + fig('לחיצה ימנית: אותו תפריט בכל רשימה', img('mov-menu.png', '470px')) + '</div>'],
  '5-settings': [1500, 'Settings <small style="font-weight:400;font-size:14px">(הנקודות והשורות להמחשה בלבד)</small>', '<div class="row">' + fig('היום', img('set-before.png', '473px')) + fig('הצעה: כותרות ונקודה, אותו סדר בדיוק', img('set-after.png', '473px')) + fig('הצעה: Changed only, עם Reset לכל שורה', img('set-changed.png', '473px')) + '</div>'],
  '6-sectors': [1240, 'הלשוניות של Sectors <small style="font-weight:400;font-size:14px">(הסדר לא משתנה)</small>', fig('היום', img('sec-before.png', '1192px')) + fig('הצעה <small>· קו ושם קטן לפני Quant ולפני Studies. בחלון צר מ-1280 פיקסלים נשארים רק הקווים</small>', img('sec-names.png', '1192px'))],
  '7-window': [1500, 'מה האייקון בשולחן העבודה פותח <small style="font-weight:400;font-size:14px">(איור של מסגרת החלון; המראה ב-Windows יהיה קצת אחר)</small>', '<div class="row">' + fig('א · חלון משלו <small>· בלי לשוניות ובלי שורת כתובת, המחיר בכותרת החלון</small>', own('(3) NVDA 834.34 +2.85% · ChartLab', 'win-app.png', 716, 310)) + fig('ב · לשונית בדפדפן, כמו היום <small>· הכותרת החיה נראית בלשונית</small>', tab('(3) NVDA 834.34 +2.85%…', 'win-app.png', 716, 280)) + '</div>'],
  '8-second-screen': [1500, 'מסך שני: דף בחלון משלו, מתוך Ctrl+K', '<div class="row">' + fig('מסך 1 · הגרף נשאר במקומו', own('NVDA 834.34 +2.85% · ChartLab', 'win-app.png', 716, 310)) + fig('מסך 2 · למשל Portfolio', own('Portfolio · ChartLab', 'win-port.png', 716, 310)) + '</div>'],
};
(async () => {
  const b = await chromium.launch();
  await Promise.all(Object.entries(S).map(async ([name, [w, title, body]]) => {
    const p = await b.newPage({ viewport: { width: w, height: 80 }, deviceScaleFactor: 2 });
    await p.setContent(page(title, body, w)); await p.waitForTimeout(250);
    await p.screenshot({ path: `v2/sheet-${name}.png`, fullPage: true });
  }));
  await b.close();
})();
