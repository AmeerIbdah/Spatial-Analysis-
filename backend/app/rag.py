import json, re
from .config import KNOWLEDGE_DIR
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Retrieve only from the existing cited corpus. No generated legal/plan passages.
def collect_chunks():
    return json.loads((KNOWLEDGE_DIR / 'index.json').read_text(encoding='utf-8'))


def normalize(s):
    return re.sub('[ًٌٍَُِّْـ]', '', s.lower()).translate(str.maketrans('أإآىة', 'ااايه'))


STOP = set('ما هل في من عن علي شو كيف وين الذي التي هي هو اي ماذا تقول تقولها حول بشان بخصوص بخصوصها توصيات توصيه خطه بلديه قانون تشريع نظام ماده حكم احكام ارض اراضي تخطيط نفايات رام الله رقم سنه قرار مجلس وزراء اداره صلبه مصدر معلومات توجد يوجد تتناول توصي تقترح'.split())


def terms(s):
    s = normalize(s)
    # Synonyms for the same documented concepts; not new claims or documents.
    s = re.sub(r'نظام تحديد المواقع(?: العالمي)?|جي بي اس', ' gps ', s)
    output = set()
    for w in re.findall(r'\w+', s):
        if w.startswith('وال') and len(w) > 5:
            w = w[3:]
        elif w.startswith('ال') and len(w) >= 5:
            w = w[2:]
        if w not in STOP and (len(w) >= 3) and not w.isdigit():
            output.add(w)
    return output


def search_documents(query, top_k=3):
    chunks = collect_chunks()
    q = normalize(query)
    specific = terms(query)
    if not specific or not chunks:
        return []
    legal = bool(re.search(r'قانون|تشريع|ماده|احكام|قرار مجلس|نظام اداره', q))
    plan = not legal and bool(re.search(r'خطه|seacap', q))
    # Keep short meaningful tokens (GPS, فرز). Remove the article prefix, not the topic.
    # Only exact normalized topic overlap is sufficient for retrieval.
    corpus = [normalize(x['text']) for x in chunks]
    mat = TfidfVectorizer(analyzer='char_wb', ngram_range=(3, 5)).fit_transform(corpus + [q])
    scores = cosine_similarity(mat[-1], mat[:-1]).ravel()
    ranked = []
    for i, chunk in enumerate(chunks):
        if legal and not chunk.get('article'):
            continue
        if plan and not chunk.get('page'):
            continue
        overlap = specific & terms(chunk['text'])
        if not overlap:
            continue
        # Exact topic overlap takes priority; character similarity breaks ties.
        ranked.append((len(overlap), float(scores[i]), i))
    ranked.sort(reverse=True)
    return [{**chunks[i], 'score': round(score, 4)} for _, score, i in ranked[:top_k]]
