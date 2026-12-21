// «فردا تعطیله؟» report form → email (Cloudflare Worker, api.fardatatile.ir/report).
// Sends each report to the owner's verified address through Cloudflare Email Routing (send_email binding MAILER).
// Accepts JSON (app.js) or a normal form POST (no-JS; redirects back to /gozaresh/?ok=1).
import { EmailMessage } from 'cloudflare:email';

const SITE = 'https://fardatatile.ir';
const ALLOWED = [SITE, 'https://www.fardatatile.ir', 'https://qqsalar1.github.io'];
const FROM = 'report@fardatatile.ir';
const TO = 'salar3295s2@gmail.com';
const FIELDS = [['نوع مشکل', 60], ['متن', 2000], ['صفحه یا شهر', 150], ['لینک منبع', 500], ['راه تماس', 150], ['آمده از صفحه', 300]];
const TYPES = ['اطلاعات اشتباه یا قدیمی', 'اطلاعیه‌ی جاافتاده', 'مشکل فنی سایت', 'پیشنهاد', 'سایر'];
const hits = new Map();   // per-isolate rate limit: ip -> [timestamps]

function cors(origin) {
  const o = ALLOWED.includes(origin) ? origin : SITE;
  return { 'Access-Control-Allow-Origin': o, 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type, Accept', 'Access-Control-Max-Age': '86400', 'Vary': 'Origin' };
}
function json(obj, status, origin) {
  return new Response(JSON.stringify(obj), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', ...cors(origin) } });
}
function b64(s) { const b = new TextEncoder().encode(s); let bin = ''; for (const x of b) bin += String.fromCharCode(x); return btoa(bin); }
function wrap76(s) { return s.replace(/.{1,76}/g, '$&\r\n'); }
function clean(v, max) { return String(v == null ? '' : v).replace(/\r\n?/g, '\n').replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, '').trim().slice(0, max); }

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const origin = req.headers.get('Origin') || '';
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors(origin) });
    if (url.pathname === '/health') return json({ ok: true }, 200, origin);
    if (url.pathname !== '/report' || req.method !== 'POST') return json({ success: false, message: 'not found' }, 404, origin);
    if (origin && !ALLOWED.includes(origin)) return json({ success: false, message: 'origin not allowed' }, 403, origin);
    const ctype = req.headers.get('Content-Type') || '';
    const isForm = !ctype.includes('application/json');
    const back = (q) => Response.redirect(`${SITE}/gozaresh/?${q}`, 303);
    if (+(req.headers.get('Content-Length') || 0) > 20000) return isForm ? back('err=1') : json({ success: false, message: 'too large' }, 413, origin);
    let data = {};
    try {
      if (isForm) { const fd = await req.formData(); for (const [k, v] of fd) data[k] = typeof v === 'string' ? v : ''; }
      else data = await req.json();
    } catch (e) { return isForm ? back('err=1') : json({ success: false, message: 'bad body' }, 400, origin); }
    if (!data || typeof data !== 'object') return json({ success: false, message: 'bad body' }, 400, origin);
    // honeypot: pretend success, send nothing
    if (clean(data._honey, 200)) return isForm ? back('ok=1') : json({ success: true }, 200, origin);
    const f = {}; for (const [k, max] of FIELDS) f[k] = clean(data[k], max);
    if (!TYPES.includes(f['نوع مشکل'])) f['نوع مشکل'] = 'سایر';
    if (f['متن'].length < 10) return isForm ? back('err=1') : json({ success: false, message: 'text too short' }, 422, origin);
    if (f['لینک منبع'] && !/^https?:\/\/\S+$/i.test(f['لینک منبع'])) f['لینک منبع'] = '(نامعتبر) ' + f['لینک منبع'];
    const ip = req.headers.get('CF-Connecting-IP') || 'x', now = Date.now();
    const list = (hits.get(ip) || []).filter((t) => now - t < 600000);
    if (list.length >= 5) return isForm ? back('err=1') : json({ success: false, message: 'rate limited' }, 429, origin);
    list.push(now); hits.set(ip, list);
    if (hits.size > 5000) hits.clear();

    const country = (req.cf && req.cf.country) || '';
    const lines = [
      'گزارش تازه از فرم «فردا تعطیله؟»', '',
      'نوع مشکل: ' + f['نوع مشکل'],
      'صفحه یا شهر: ' + (f['صفحه یا شهر'] || '—'),
      'لینک منبع: ' + (f['لینک منبع'] || '—'),
      'راه تماس: ' + (f['راه تماس'] || '—'),
      'آمده از صفحه: ' + (f['آمده از صفحه'] || '—'), '',
      'متن:', f['متن'], '',
      '—', `زمان (تهران): ${new Date().toLocaleString('fa-IR', { timeZone: 'Asia/Tehran', dateStyle: 'medium', timeStyle: 'short' })} · کشور: ${country || '?'} · ${isForm ? 'فرم بدون جاوااسکریپت' : 'فرم سایت'}`,
    ];
    const subjText = 'گزارش مشکل — فردا تعطیله؟ — ' + f['نوع مشکل'] + (f['صفحه یا شهر'] ? ' — ' + f['صفحه یا شهر'].slice(0, 40) : '');
    const replyTo = /^[^\s@<>]+@[^\s@<>]+\.[a-z]{2,}$/i.test(f['راه تماس']) ? f['راه تماس'] : '';
    const mid = `<${crypto.randomUUID()}@fardatatile.ir>`;
    const raw = [
      `From: =?UTF-8?B?${b64('فردا تعطیله؟ — فرم گزارش')}?= <${FROM}>`,
      `To: <${TO}>`,
      replyTo ? `Reply-To: <${replyTo}>` : null,
      `Subject: =?UTF-8?B?${b64(subjText)}?=`,
      `Message-ID: ${mid}`,
      `Date: ${new Date().toUTCString().replace('GMT', '+0000')}`,
      'MIME-Version: 1.0',
      'Content-Type: text/plain; charset=UTF-8',
      'Content-Transfer-Encoding: base64',
      '',
      wrap76(b64(lines.join('\r\n'))),
    ].filter((x) => x !== null).join('\r\n');
    try {
      await env.MAILER.send(new EmailMessage(FROM, TO, raw));
    } catch (e) {
      console.log('send failed: ' + (e && e.message));
      return isForm ? back('err=1') : json({ success: false, message: 'send failed', detail: String(e && e.message || e).slice(0, 200) }, 502, origin);
    }
    return isForm ? back('ok=1') : json({ success: true }, 200, origin);
  },
};
