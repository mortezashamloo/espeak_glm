# espeak_glm

eSpeak NG ویندوزی با سه چیز که در نسخه‌ی رسمی نیست:

1. **کلمه‌های انگلیسی داخل متن فارسی با لهجه‌ی آمریکایی** خوانده می‌شوند (بقیه‌ی زبان‌ها دست‌نخورده). لهجه قابل تعویض است: `ESPEAK_FA_ENGLISH=uk` برای بریتانیایی.
2. **ایموجی در متن فارسی** سه حالت دارد: خواندن همه / فقط پرچم‌ها / هیچ (پیش‌فرض: هیچ). از `ESPEAK_FA_EMOJI` خوانده می‌شود.
3. **صدای SAPI5 واقعی** — نسخه‌ی رسمی espeak-ng موتور COM را نصب می‌کند ولی توکن صدا در رجیستری SAPI ثبت نمی‌کند (بخش مربوطه در `Product.wxs` آپ‌استریم کامنت شده است). این ریپو برای ۱۱ زبان توکن صدا در MSI ثبت می‌کند (فارسی و English-US پیش‌فرض) و موتور ۳۲ و ۶۴ بیتی هر دو در MSI نام `x64` نصب می‌شوند.

سازگار با **Windows 7 و بالاتر**: بدون وابستگی XAudio2، CRT استاتیک (`/MT`)، بدون import از UCRT/VC++ runtime؛ در هر بیلد به‌صورت خودکار با `check-win7-imports.py` بررسی می‌شود. اسلایدرهای سرعت/زیر‌وبمی/بلندی، هجی‌کردن (`<spell>`)، bookmark ها (که صفحه‌خوان‌ها استفاده می‌کنند) و ادغام روان کلمه‌ها (JAWS بین هر کلمه bookmark می‌گذارد) کار می‌کنند.

CI هر دو معماری (x86 و x64) را می‌سازد، روی خودِ رانر ویندوز نصب می‌کند، صدا را از راه SAPI واقعی تست می‌کند و MSI + بسته‌ی zip را در artifact می‌گذارد.

## دانلود

تب **Actions** ← workflow `windows-sapi` ← آخرین اجرای سبز ← artifact ها:

| Artifact | محتوا |
|---|---|
| `espeak-ng-sapi5-win7-x64` / `espeak-ng-sapi5-win7-x86` | `espeak-ng-data/`، `x86/` و `x64/` (DLL ها)، `install-sapi.bat`، `uninstall-sapi.bat`، `remove-espeak-registry.py`، `msi/espeak-ng-*.msi` |
| `sapi5-test-wav-*` | صدای تست‌شده در CI (جمله‌ی فارسی با کلمه‌های انگلیسی) |

## نصب

**روش الف — بسته‌ی zip (توصیه‌شده، روی ویندوز ۷ تست‌شده):**

1. artifact را باز کنید و JAWS / NVDA را ببندید.
2. روی `install-sapi.bat` راست‌کلیک ← **Run as administrator**.
3. منو می‌پرسد کدام صداها را می‌خواهید (۱۱ صدا؛ پیش‌فرض فارسی و English-US). می‌توانید یک صدای دلخواه eSpeak هم بدهید، مثلاً `fa+f3`.
   بدون منو: `install-sapi.bat fa en-us de`
4. صدا را در JAWS یا NVDA انتخاب کنید (NVDA: Settings ← Speech ← Synthesizer ← SAPI 5).

**روش ب — MSI:** در صفحه‌ی Custom Setup گزینه‌ی SAPI5 voices را باز کنید و صداها را تیک بزنید. روی ویندوز ۶۴ بیتی فقط MSI نام `x64` را نصب کنید (موتور ۳۲ بیتی داخلش هست). اگر قبلاً از BAT نصب کرده‌اید، اول `uninstall-sapi.bat` را اجرا کنید.

**حذف:** Programs and Features یا `uninstall-sapi.bat`. برای پاک‌کردن ردپاهای قدیمی eSpeak از رجیستری: `python remove-espeak-registry.py` (فهرست می‌کند) و بعد با `--delete` (اول از هر کلید `.reg` پشتیبان می‌گیرد).

## تنظیم لهجه و ایموجی در ویندوز

* `ESPEAK_FA_ENGLISH`: `us` (پیش‌فرض) یا `uk`. مثال: `setx ESPEAK_FA_ENGLISH uk /M` (Administrator) و راه‌اندازی دوباره‌ی JAWS/NVDA.
* `ESPEAK_FA_EMOJI`: `all` / `flags` / `off` (پیش‌فرض).

## ساخت توسط خودتان

CI از سورس espeak-ng (پیش‌فرض: commit `e47af4c2` — آخرین commit ای که همه‌ی پچ‌های این ریپو رویش تمیز نصب می‌شوند؛ در Run workflow قابل تغییر) checkout می‌گیرد، pcaudiolib را کنارش می‌گذارد و این اسکریپت‌ها را اجرا می‌کند:

| اسکریپت | کار |
|---|---|
| `scripts/apply-espeak-fix.py --no-emoji` | لهجه‌ی آمریکایی + حالت‌های ایموجی + کامپایل `*_extra` دیکشنری‌ها |
| `scripts/apply-sapi-win7.py` | سازگاری ویندوز ۷ (حذف XAudio2، CRT استاتیک) + رفتار واقعی SAPI5 (سرعت/زیر‌وبمی/بلندی، هجی، bookmark، ادغام کلمه‌های JAWS) |
| `scripts/apply-sapi-msi.py` | ثبت موتور و ۱۱ توکن صدای انتخابی در MSI (x64 شامل موتور ۳۲ بیتی) |
| `scripts/check-win7-imports.py` | اگر DLL روی ویندوز ۷ بالا نیاید بیلد را قرمز می‌کند |
| `scripts/test-sapi5.ps1` | تست سرتاسری SAPI روی رانر (شمارش توکن‌ها، CoCreate، speak فارسی، خروجی WAV) |

فایل‌های `.bat` باید در `scripts/` ریپو بمانند (بسته‌ی zip از همان‌جا جمع می‌شود).

## محدودیت‌ها

* هر صدای SAPI5 یک زبان است (محدودیت SAPI). فقط فارسی و English-US پیش‌فرض نصب می‌شوند.
* وقتی صفحه‌خوان یک علامت نگارشی تنها را بفرستد (حرکت با کلیدهای جهت روی کاراکترها)، صدا اسم علامت را می‌گوید — خواسته‌ی خود صفحه‌خوان است.
* برای NVDA، eSpeak NG داخلی خودش کنترل بیشتری می‌دهد؛ صدای SAPI5 بیشتر برای JAWS و برنامه‌های SAPI5 دیگر است.

## مجوز

eSpeak NG با **GPL-3.0-or-later** منتشر شده و تغییرات این ریپو هم با همان مجوز است. آپ‌استریم: <https://github.com/espeak-ng/espeak-ng>.
