# إدارة النفايات الذكية — رام الله
نموذج أكاديمي، لا يُستخدم لاتخاذ قرار تركيب أو ملاحة حقيقية.

## التشغيل
افتح Docker Desktop ثم PowerShell داخل جذر المشروع. إذا لا يوجد `.env` انسخ `.env.example` إليه وأضف مفتاح Groq الخاص بك داخل `OPENAI_API_KEY` (اختياري للتوجيه المحلي). لا تشارك `.env`.
```powershell
$env:COMPOSE_PROJECT_NAME = "smart_waste_management_ramallah"
powershell -ExecutionPolicy Bypass -File .\START.ps1
```
الموقع http://localhost:5173 وواجهة API http://localhost:8000/docs. لا تستخدم `docker compose down -v`. على جهاز جديد تُستورد الجداول الناقصة تلقائياً من البيانات المرفقة.

## الاستخدام
اختر الطبقات، ارسم مضلعاً أو انقر نقطة. اسأل عن تحليل قرب نقاط النفايات، ترشيح مواقع، استعمالات الأراضي، سكان 2026، أسر ومساكن 2017، مسار شاحنة، أو تحليل متكامل للنفايات. المسافات العادية مستقيمة؛ أداة المسار الجديدة تعتمد شبكة طرق موجهة.

## التحقق
```powershell
docker compose exec backend python -m app.smoke
docker compose exec -T backend python -m app.test_extensions --live
py -3.11 .\scripts\RUN_FINAL_TESTS.py
```
احفظ نسخة CSV قبل الاختبار الأخير لأنه يستبدلها. نتائج 30/30 وسجل الإضافات في docs. الاختبارات المحلية 20/20.

## التسليم
`docs/FINAL_REPORT.pdf` التقرير النهائي، `ARCHITECTURE.png` المخطط، `DATA_SOURCES.md` المصادر والقيود. بيانات PCBS على مستوى تجمع رام الله؛ لا توزيع على الأحياء. نقطة النفايات سلة صغيرة فقط. المسار تجريبي غير معتمد. شروط نشر البيانات غير متحققة؛ اجعل المستودع خاصاً للمراجعين المصرح لهم حتى تتأكد من حقوق إعادة الاستخدام.
