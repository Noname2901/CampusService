"""Offline reproducible proxy evaluation. Optional Ollama zero/few-shot evaluation."""
from pathlib import Path
import json, os, sys, urllib.request
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.metrics.pairwise import cosine_similarity

root = Path(__file__).resolve().parent
data = json.loads((root/'issues.json').read_text())
words = {
'computer': ['keyboard','mouse','software','компьютер'],
'projector': ['projector','hdmi','display','экран'],
'network': ['wifi','wi-fi','internet','желі'],
'audio': ['audio','speaker','sound','дыбыс'],
'printer': ['printer','print','сканер','принтер'],
'other': ['thermostat','light','climate','розетка']}
labels = list(words)
def rule(text):
    scores = [sum(w in text.lower() for w in words[k]) for k in labels]
    return labels[scores.index(max(scores))] if max(scores) and scores.count(max(scores)) == 1 else 'unknown'
docs = [' '.join(v) for v in words.values()]
vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5)).fit(docs)
sim=cosine_similarity(vec.transform([x['title'] for x in data]),vec.transform(docs))
result={'A':[rule(x['title']) for x in data], 'T':[labels[s.argmax()] if s.max()>0 else 'unknown' for s in sim]}
if '--ollama' in sys.argv:
    examples='My microphone is silent -> audio. DHCP lease expired -> network. The socket is damaged -> other. Toner is empty -> printer. HDMI input blank -> projector. Operating system froze -> computer.'
    for mode in ['B','C']:
        result[mode]=[]
        for entry in data:
            prompt='Classify this equipment issue. Return one label: '+', '.join(labels+['unknown'])+'. '+(examples if mode=='C' else '')+'\nIssue: '+entry['title']
            payload=dict(model=os.getenv('MODEL','qwen2.5:3b'),prompt=prompt,stream=False,options={'temperature':0,'seed':42})
            req=urllib.request.Request('http://localhost:11434/api/generate',json.dumps(payload).encode(),{'Content-Type':'application/json'})
            raw=json.load(urllib.request.urlopen(req,timeout=120))
            with (root/'ollama_raw.jsonl').open('a') as out: out.write(json.dumps([mode,entry['url'],raw],ensure_ascii=False)+'\n')
            label=raw['response'].strip().lower()
            result[mode].append(label if label in labels else 'unknown')
gold=[x['group'] for x in data]
metrics={k:dict(correct=sum(a==b for a,b in zip(gold,p)), accuracy=accuracy_score(gold,p),macro=f1_score(gold,p,labels=labels,average='macro',zero_division=0),per=f1_score(gold,p,labels=labels,average=None,zero_division=0).tolist()) for k,p in result.items()}
(root/'evaluation.json').write_text(json.dumps(dict(pred=result,metrics=metrics),indent=2))
with (root/'examples.jsonl').open('w') as f:
    for x in data: f.write(json.dumps(x,ensure_ascii=False)+'\n')
print(metrics)
