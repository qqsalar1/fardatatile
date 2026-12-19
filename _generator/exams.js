/* فردا تعطیله؟ — exam-format data (first semester 1405). Updated by the scheduled news check; see UPDATE.md «Exams».
   Schema per entry: scope (national|province), province, level (schools|retake12|universities), mode (inperson|online|mixed|unannounced),
   from/to (Jalali YYYY-MM-DD or ''), dates (free text when no exact range), detail, announcer, outlet, sourceType, url, text (full sentence, never clipped),
   publishedAt ('Mon 2026-12-14 2:21 PM (UTC+03:30)' or date-only '2026-12-15'), links (optional extra [{outlet,url}]).
   Rule (user, 2026-12-19): «اولویت حضوری» or similar non-committal wording = mode unannounced. Only an explicit statement sets inperson/online. */
window.FT_EXAMS = {
 "checkedAt": "Sun 2026-12-20 12:03 AM (UTC+03:30)",
 "entries": [
  {"scope":"national","level":"schools","mode":"inperson","from":"","to":"","dates":"دی‌ماه، طبق برنامه‌ی هر مدرسه",
   "detail":"پایه‌های هفتم تا دوازدهم: امتحان داخلی با برنامه‌ی دبیران و شورای مدرسه؛ دوره‌ی ابتدایی: ارزشیابی معلم.",
   "announcer":"وزیر آموزش و پرورش (علیرضا کاظمی)","outlet":"خبرگزاری دانشجو","sourceType":"official",
   "url":"https://snn.ir/fa/news/1505887/","text":"برنامه امتحانات نیز اعلام شده است و امتحانات به‌صورت حضوری برگزار خواهد شد.",
   "publishedAt":"Mon 2026-12-14 2:21 PM (UTC+03:30)",
   "links":[{"outlet":"خبرگزاری مهر (جزئیات مرکز ارزشیابی)","url":"https://www.mehrnews.com/news/7043277/"}]},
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
   "publishedAt":"Thu 2026-12-17 5:57 PM (UTC+03:30)"},
  {"scope":"province","province":"خراسان رضوی","level":"schools","mode":"inperson","from":"1405-10-07","to":"1405-10-21","dates":"",
   "detail":"متوسطه‌ی اول و دوم: امتحان داخلی همزمان با کلاس‌ها؛ مدارسی که مجوز تعطیلی کلاس می‌گیرند حداکثر دو هفته در همین بازه.",
   "announcer":"مدیرکل آموزش و پرورش خراسان رضوی (صفدر سلطانی)","outlet":"پیام خراسان (به نقل از ایسنا)","sourceType":"official",
   "url":"https://www.payamekhorasan.ir/Fa/News/992895/","text":"مدیرکل آموزش‌ و پرورش خراسان رضوی از برگزاری امتحانات نوبت اول مدارس از ۷ تا ۲۱ دی‌ماه به صورت حضوری و بدون تعطیلی کلاس‌های درس خبر داد.",
   "publishedAt":"2026-12-15"}
 ]
};
