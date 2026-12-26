# agaeb-elbahr metrics

أرقام حسابات «عجائب البحر» بتتحدث لوحدها كل ساعة عن طريق GitHub Actions، من غير سيرفر ولا تكلفة.

## الملف اللي التطبيق بيقراه

```
https://raw.githubusercontent.com/wasla-damietta/agaeb-elbahr-metrics/main/data/metrics.json
```

لينك ثابت، يفتح من غير توكن (الريبو عام).

## إزاي بيشتغل

- `.github/workflows/metrics.yml`: كل ساعة (دقيقة ٧) + تشغيل يدوي من تاب Actions.
- `scripts/fetch_metrics.py`: بيقرا الصفحات العامة لكل منصة ويكتب `data/metrics.json`.
- لو منصة ما اتقريتش في التشغيلة، الرقم القديم بيفضل مكانه وبيتعلّم `connected: false` مع ملاحظة بالسبب.

## شكل الملف

```json
{
  "generated_at": "2026-12-13T18:35:55+02:00",
  "accounts": { "youtube": "@agaeb.elbahr", "tiktok": "@agaeb.elbahr", "instagram": "agaeb.elbahr", "telegram": "@ajaeb_albahr", "facebook": "Agaeb Elbahr" },
  "platforms": {
    "youtube": { "handle": "@agaeb.elbahr", "followers": 44, "posts": 53, "views": 34607, "likes": 6, "comments": null, "connected": true, "source": "youtube channel page", "note": null }
  },
  "totals": { "followers": 127, "posts": 134, "views": 34607, "likes": 98, "comments": null },
  "history": [ { "date": "2026-12-13", "at": "...", "totals": {}, "followers": {} } ]
}
```

`history` بيحفظ نقطة واحدة لكل يوم، آخر ٩٠ يوم.

## ملاحظات المصادر

| المنصة | المصدر | ملاحظة |
| --- | --- | --- |
| يوتيوب | صفحة القناة /about | المشتركين + الفيديوهات + إجمالي المشاهدات. اللايكات مجموع أحدث ١٠ فيديو. |
| تيك توك | صفحة البروفايل | متابعين + فيديوهات + إعجابات. المشاهدات مش متاحة للزائر. |
| إنستجرام | مش بيتقري من Actions | إنستجرام بيحوّل أي طلب من سيرفر لصفحة تسجيل الدخول ويرفض الـAPI بـ429، فالسيرفر مش بيشوفه. الرقم بيفضل آخر قراءة موثوقة من المتصفح وبيتعلّم `connected: false`. |
| تليجرام | صفحة t.me العامة | المشتركين بس. |
| فيسبوك | محتاج توكن Graph API | بيتساب آخر رقم معروف. |

---

Mohamed ELSHARKAWY 2026©
