/* فردا تعطیله؟ — exam-format data (first semester 1405). Updated by the scheduled news check; see UPDATE.md «Exams».
   Schema per entry: scope (national|province), province, level (schools|retake12|universities), mode (inperson|online|mixed|unannounced),
   from/to (Jalali YYYY-MM-DD or ''), dates (free text when no exact range), detail, announcer, outlet, sourceType, url, text (full sentence, never clipped),
   publishedAt ('Mon 2026-12-14 2:21 PM (UTC+03:30)' or date-only '2026-12-15'), links (optional extra [{outlet,url}]).
   Rule (user, 2026-12-19): «اولویت حضوری» or similar non-committal wording = mode unannounced. Only an explicit statement sets inperson/online. */
window.FT_EXAMS = {
 "checkedAt": "Mon 2026-12-21 10:45 AM (UTC+03:30)",
 "entries": [
  {"scope":"national","level":"schools","mode":"inperson","from":"","to":"","dates":"دی‌ماه، طبق برنامه‌ی هر مدرسه",
   "detail":"پایه‌های هفتم تا دوازدهم: امتحان داخلی با برنامه‌ی دبیران و شورای مدرسه؛ دوره‌ی ابتدایی: ارزشیابی معلم.",
   "announcer":"وزیر آموزش و پرورش (علیرضا کاظمی)","outlet":"خبرگزاری دانشجو","sourceType":"official",
   "url":"https://snn.ir/fa/news/1505887/","text":"برنامه امتحانات نیز اعلام شده است و امتحانات به‌صورت حضوری برگزار خواهد شد.",
   "publishedAt":"Mon 2026-12-14 2:21 PM (UTC+03:30)",
   "links":[{"outlet":"خبرگزاری مهر (جزئیات مرکز ارزشیابی)","url":"https://www.mehrnews.com/news/7043277/"},{"outlet":"خبرگزاری مهر (سخنگوی وزارت: شایعه‌ی امتحان آنلاین تکذیب شد، ۲۷ آذر)","url":"https://www.mehrnews.com/news/7046403/"}]},
  {"scope":"national","level":"retake12","mode":"inperson","from":"1405-10-26","to":"1405-11-08","dates":"",
   "detail":"فقط برای دروس باقی‌مانده‌ی پایه‌ی دوازدهم سال‌های قبل، بزرگسالان و آموزش از راه دور؛ دوازدهمی‌های امسال امتحان داخلی مدرسه را می‌دهند.",
   "announcer":"رئیس مرکز ارزشیابی آموزش و پرورش (عبدالرضا فولادوند)","outlet":"خبرگزاری صداوسیما","sourceType":"official",
   "url":"https://www.irib-news.ir/fa/news/5994968/","text":"آزمون دانش‌آموزانی که از خرداد یا شهریور سال گذشته در برخی دروس موفق به کسب نمره قبولی نشده‌اند، همچنین دانش‌آموزان مدارس بزرگسالان و آموزش از راه دور، به‌صورت حضوری و هماهنگ برگزار خواهد شد.",
   "publishedAt":"Wed 2026-12-16 8:41 AM (UTC+03:30)",
   "links":[{"outlet":"خبرگزاری مهر (تاریخ ۲۶ دی تا ۸ بهمن)","url":"https://www.mehrnews.com/news/7043277/"}]},
  {"scope":"national","level":"universities","mode":"unannounced","from":"1405-11-03","to":"","dates":"",
   "detail":"امتحانات پایان نیمسال همه‌ی دانشگاه‌ها هماهنگ از ۳ بهمن شروع می‌شود؛ حضوری یا مجازی بودنش هنوز اعلام نشده.",
   "announcer":"معاون آموزشی وزارت علوم (ابوالفضل واحدی)","outlet":"خبرگزاری مهر","sourceType":"official",
   "url":"https://www.mehrnews.com/news/7045896/","text":"امتحانات پایان نیمسال دانشگاه‌های سراسر کشور به صورت هماهنگ از سوم بهمن‌ماه آغاز خواهد شد.",
   "publishedAt":"Thu 2026-12-17 5:57 PM (UTC+03:30)",
   "links":[{"outlet":"صداوسیما (وزیر علوم: اصل بر حضوری بودن است، تصمیم متمرکز اعلام می‌شود)","url":"https://www.irib-news.ir/fa/news/5995529/"},{"outlet":"آسیانیوز (سخنگوی وزارت کشور: احتمال تغییر شیوه‌ی برگزاری، ۲۸ آذر)","url":"https://www.asianewsiran.com/fa/newsagency/44267/university-exams-online-or-in-person"}]},
  {"scope":"province","province":"خراسان رضوی","level":"schools","mode":"inperson","from":"1405-10-07","to":"1405-10-30","dates":"",
   "detail":"متوسطه‌ی اول و دوم حضوری از ۷ تا ۳۰ دی؛ ابتدایی غیرحضوری (ارزشیابی کیفی با تشخیص آموزگار). تصمیم کلاس‌های هفته‌ی دوم دی هنوز اعلام نشده.",
   "announcer":"مدیرکل آموزش و پرورش خراسان رضوی (صفدر سلطانی)","outlet":"خبرگزاری مهر","sourceType":"official",
   "url":"https://www.mehrnews.com/news/7046452/","text":"مدیرکل آموزش و پرورش خراسان رضوی گفت: تدبیر شده تا آزمون‌ها در دوره‌های متوسطه اول و دوم در بازه زمانی ۷ تا ۳۰ دی‌ماه به‌صورت حضوری برگزار شود، اما در مقطع ابتدایی، امتحانات غیرحضوری است.",
   "publishedAt":"Fri 2026-12-18 1:29 PM (UTC+03:30)",
   "links":[{"outlet":"پیام خراسان (اطلاعیه‌ی قبلی، بازه‌ی ۷ تا ۲۱ دی)","url":"https://www.payamekhorasan.ir/Fa/News/992895/"}]},
  {"scope":"province","province":"اردبیل","level":"schools","mode":"inperson","from":"1405-10-07","to":"1405-10-30","dates":"",
   "detail":"متوسطه‌ی اول از ۷ تا ۲۴ دی و متوسطه‌ی دوم از ۷ تا ۳۰ دی، حضوری.",
   "announcer":"مدیرکل آموزش و پرورش اردبیل (سید اردشیر رشیدی آل‌هاشم)","outlet":"پانا (به نقل از آموزش و پرورش اردبیل)","sourceType":"official",
   "url":"https://www.pana.ir/%D8%A8%D8%AE%D8%B4-%D8%A7%D8%B1%D8%AF%D8%A8%DB%8C%D9%84-44/1771098-%D8%A8%D8%B1%DA%AF%D8%B2%D8%A7%D8%B1%DB%8C-%D8%AD%D8%B6%D9%88%D8%B1%DB%8C-%D9%85%D9%86%D8%B8%D9%85-%D8%A7%D9%85%D8%AA%D8%AD%D8%A7%D9%86%D8%A7%D8%AA-%D8%AF%D8%A7%D9%86%D8%B4-%D8%A2%D9%85%D9%88%D8%B2%D8%A7%D9%86-%D8%AF%D8%B1-%D8%AF%DB%8C-%D9%85%D8%A7%D9%87","text":"آزمون‌های هماهنگ کشوری و امتحانات مدارس مطابق برنامه زمان‌بندی و دستورالعمل‌های ابلاغی وزارت آموزش‌وپرورش برگزار خواهد شد و امتحانات به‌صورت حضوری خواهد بود.",
   "publishedAt":"Sun 2026-12-20 12:20 PM (UTC+03:30)"}
 ]
};
