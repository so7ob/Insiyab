# تتبّع تحسينات تجربة انسياب

نقطة القياس `37557c2` على develop. تطابق شجرة ملفاتها شجرة المرجع `e77fbe9` على main. لا تعني المقارنة تطابق خادم التشغيل. أُجريت القياسات على PostgreSQL 16 محلي ووسائط مؤقتة وChromium. الأرقام المنسوبة إلى التقرير من تدقيق الواجهة المرفق. البقية من اختبارات محلية قبل التصحيح. لكل سطر اختبار مستقل نجح بعد التغيير.

| الملاحظة | الدليل السابق | النتيجة المرئية أو المحفوظة | مواضع التغيير الرئيسية | الاختبار الناجح |
|---|---|---|---|---|
| UX-01 | عنوان الفكرة حوّل الأصل إلى بديل | التبويب للتصفّح والزر لاختيار الرسم. يحدّد «تقيّم الآن» المرشح | static/app/ballot.js وcontroller.js | test_ux01_browsing |
| UX-02 | سجّل التدقيق بداية الحفظ عند 717 في ارتفاع 720 | تذييل مستقل وحفظ كامل الارتفاع مع تمرير المتن | static/styles/server.css وstatic/app/ballot.js | test_ux02_save_position |
| UX-03 | بداية التطبيق عند 911.69 في ارتفاع 855 | التطبيق والإلغاء يظهران قبل التمرير والإدارة قابلة للطي | static/naht/views.css وviews.js | test_ux03_angle_position |
| UX-04 | لم يجد المتصفح زرًا باسم «حفظ باسم» عند 320 | يحتفظ الزر باسمه المعلن عند اختفاء النص | templates/editor.html | test_ux04_accessible_save |
| UX-05 | اختفى الاسترداد عند 320 بعد 503 | تتوفر إعادة المحاولة بحالة معلنة ويستمر التراجع | static/editor/account.js وstyle.css وtemplates/editor.html | test_ux05_retry |
| UX-06 | ظهر «اختياري» لوظيفتين | «اختياراتي فقط» مستقلة عن عرض أصول النمط ودمج المحفوظ | static/app/personal.js وshell.js وcollections.js | test_ux06_display |
| UX-07 | ظهر ١ من ٧٤ مع وجود مسودة فوق تصويت | يتضح عدد مسودات التعديل وغياب الدرجة وانطباقها | static/app/shell.js وresults.js | test_ux07_saved_and_draft |
| UX-08 | لم يصل التركيز للرسم المحدد من فكرة أخرى | ينقل «انتقل إلى اختياري» التركيز إلى المرشح | static/app/ballot.js وcontroller.js | test_ux08_locate |
| UX-09 | ظهر الفرز دون تفسير الفراغ | يسبق الشبكة سبب يتبع وضع النتيجة وإذن عرضها | static/app/results.js | test_ux09_winner_explanations |
| UX-10 | تجاوز الرجوع الشبكة بعد القدوم من المجموعات | يستعيد السجل البحث والمرشح والتركيز ويُبقي التعديل مسودة | static/app/session.js وcontroller.js وshell.js | test_ux10_history_and_filter |
| UX-11 | فرق 356 بكسل بين بدايتي الصورتين | فرق لا يتجاوز 200 عند 32 و72 بالمقاس الفعلي | static/styles/comparison.css وstatic/app/comparison.js | test_ux11_comparison |
| UX-12 | لم تظهر عبارة المعرّف المستقل | فُصل المصدر وظهور الجولة عن ظهور النتائج وظهر مانع الفتح | templates/manage.html وballots/views.py | test_ux12_identification_and_open_round |
| UX-13 | أخطأت خمسة طلبات GET بالرمز 500 | تأكيد وإلغاء ومراجعة وصلاحية وإتمام في النطاقين | ballots/removal.py | test_ux13_confirm_and_cancel |
| UX-14 | التجاهل المبكر طلب مسودة غير موجودة | لا طلب لتغيير محلي بحت. ينتظر التجاهل الكتابة الجارية | static/app/session.js | test_ux14_discard |
| UX-15 | صورة واحدة من خمس حملت اتجاه الاختيار | تشترك الصور في التصيير وتُعلن المعاينة البديلة | static/app/artwork.js وballot.js | test_ux15_matching_views |
| UX-16 | ذكر التدقيق 73 دون النصاب مع بطاقة بلا نجوم | صفر مؤهل بالنجوم مع بقاء البطاقة والمشارك | ballots/tally.py وstatic/app/results.js | test_ux16_eligible_combinations |
| UX-17 | اسم الملف المعروض SVG في الحالتين | اسم منقح ووقت وهوية ومصغرة خاصة مع تمييز المسودة المعدلة | ballots/editor/api.py وsources.py وstatic/editor/account.js | test_ux17_import_labels_and_private_thumbnails |
| UX-18 | ظهر اسم الاستثناء BadZipFile | إرشاد عربي للحقل وفتح إصدار تحرير قبل طلب الملف | ballots/artwork/management.py وballots/editions.py وstatic/studio وtemplates/studio | test_ux18_bad_input |
| UX-19 | روابط «الأيقونات» بلا اسم مميز | تسمية بالنمط ومرشح النواقص وبحث وعودة إلى الخلية | templates/studio/overview.html وpacks.html وstatic/studio/packs.js | test_ux19_matrix |
| UX-20 | بقيت قائمة زواياي بلا اختيار بعد الحفظ | يُحدد السجل بمعرّفه وتُضبط الأوامر حسب التحديد | ballots/naht.py وstatic/naht/views.js | test_ux20_select_saved |
| UX-21 | ظل الطلب بحالة change رغم رسالة النجاح | حالة الطلب الفعلية ورقم النسخة ورابط مشروع المالك واستعادة 409 | ballots/editor/review.py وstatic/editor/account.js وtemplates/review.html | test_ux21_repeat_and_conflict |

## إعادة التحقق

ابدأ من نسخة Git كاملة في بيئة اختبار معزولة وفق [دليل الاختبار](../TESTS-AR.md). تتطلب اختبارات الحزم مكتبة Git الموجودة في artwork/packs. يُنشئ Django قواعد الاختبارات تلقائيًا. شغّل الأوامر التالية من جذر المستودع.

```bash
python3 artwork/verify.py
python manage.py import_artwork_packs artwork/packs --verify-only
INS_BROWSER_TESTS=1 bash scripts/check.sh
UX_SHOTS="$(mktemp -d)" python manage.py test qa.ux_visual --noinput
```

- يضم فحص Django حالات UX-13 و16 و17 و21. يفصل الفحص بين اختبارات المتصفح الأصلية وملفات qa.ux_* الجديدة. اختبارات الصور اختيارية، وتحتاج مسارًا محليًا فارغًا. لا تُرفَع الصور إلى المستودع.
- لاختبار الهندسة يُستخدم ترتيب الكتالوج التاريخي نفسه قبل التغيير وبعده. قارِن ملفي grid.json بالأمر cmp. لكل تطبيق معرّف وموضع نسبي وعرض وارتفاع، مما يستبعد ارتفاع الترويسة. تشمل المقارنة الوضعين مع خلفية الرموز وبدونها عند 320 و390 و768 و1366 و1920. تلتقط صور البطاقة حزمة نقطة البيع الفعلية بسبعة أنماط.
- يطابق test_all_identifiers هوية كل رسم وموقعه في التطبيق والنمط ويتحقق مسار الفحص من بصمات الوسائط. يمر test_pack_choices على البدائل العشرين لكل نمط في نقطة البيع. لا يقيس أيّ منهما الجودة الفنية. يتحقق test_glb_alternative_and_stale_render من تطابق البكسلات واستبعاد الرد المتأخر.
- تشمل فحوص المتصفح إعادة التدفق عند 200٪ واتجاه RTL واللمس والتنقل عبر لوحة المفاتيح وإظهار التركيز وأحجام الأزرار وتباين زر الحفظ واسمه وحالة الكتابة. هذه عينة من WCAG 2.2 تشمل 1.4.3 و1.4.10 و2.4.11 و2.5.8 و4.1.2 و4.1.3. يبقى اختبار قارئ شاشة بشري وأجهزة فعلية جزءًا من مراجعة الإصدار.
- تشمل الصلاحيات مصوّتًا ومشرفًا ومديرًا. يحتاج قرار المراجعة صلاحية المدير. تجري مراجعة النسخ في إجراء منفصل عن نشرها. لا ترحيلات ولا تغيير في تراخيص الرسوم أو معادلات الترتيب.
