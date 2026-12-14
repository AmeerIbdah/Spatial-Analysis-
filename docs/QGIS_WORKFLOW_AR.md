# دليل إعادة تحقق QGIS (الفحوص المنفذة موثقة في QGIS_VERIFICATION.csv وevidence/)
الصور الفعلية والنتائج الموثقة مرفقة في evidence/. الخطوات أدناه لإعادة التحقق؛ لم تُنفّذ كل الخطوات الاختيارية.
1. Browser → PostgreSQL → New Connection: Host 127.0.0.1, port 15433, database smart_waste, user gis_user, password من .env. أضف buildings, roads, waste_points, ramallah_boundary, landuse, building_density (اختر id للـview وgeom للهندسة).
2. Project CRS = EPSG:28191. استخدم Field Calculator `area($geometry)` للمساحة المستوية. مرجع 18.137 كم².
3. Processing → Buffer: waste_points, distance 200, segments 8, dissolve. Select by location: buildings intersect buffer. المرجع 116 من 3992. Intersection مع الحدود لحساب مساحة النطاق. لا تستخدم centroid لهذا الفحص.
4. Join attributes by nearest: عينة مبانٍ إلى الطرق، مقارنة المسافة الهندسية بـST_Distance.
5. Building_density: Graduated حسب building_count. المرجع 221 مربعاً ومجموع 3992 وأعلى 126. الخلايا قد تمتد خارج الحدود.
6. Landuse: استخراج المكونات المضلعة من geometry collections عند الحاجة، Dissolve by LAND_USE_TXT، area($geometry)/1000، ثم Dissolve all وحساب التغطية المرجعية 97.93%؛ انتبه للوصف الفارغ والتداخل.
7. المرشحون: اطلب /api/analysis/suitability، احفظ candidates_geojson وأضفه إلى QGIS. افحص عينة مسافة الطريق وداخل حدود الدراسة والتصنيف. سجل النتائج الفعلية.
8. Layout: عنوان ومقياس وسهم شمال ومفتاح ومصادر وتاريخ وقيود. احفظ صوراً فعلية وقارن نتائج QGIS بنتائج التطبيق.
