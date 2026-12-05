"""Extract sprint facts from the supplied source workbook, optionally draft with local Ollama."""
from pathlib import Path
import json, sys, urllib.request
from openpyxl import load_workbook
root=Path(__file__).resolve().parent
book=load_workbook(root/'metrics.xlsx',data_only=True)
rows=list(book['Items'].values)[3:]
rows=[r for r in rows if str(r[0]).startswith('#')]
reports=[]
for sprint,lo,hi,col in [(1,14,20,1),(2,21,27,2)]:
    done=[r for r in rows if r[3]=='Done' and r[5] and lo<=int(str(r[5])[:2])<=hi]
    summary=book['Summary']
    facts={'sprint':sprint,'done':[r[0] for r in done],'count':len(done),'cycle':round(sum(r[6] for r in done)/len(done),1),'review':summary.cell(9,col+1).value,'wip':summary.cell(8,col+1).value,'carry':summary.cell(10,col+1).value}
    assert facts['count']==summary.cell(5,col+1).value and facts['cycle']==summary.cell(6,col+1).value
    reports.append(facts)
    if '--ollama' in sys.argv:
        prompt='Қазақша қысқа статус-есеп жаз. Адресат — жоба жетекшісі. Жалғыз дерек төмендегі JSON. Дәл сандар мен issue ID сақталсын. Себеп, келісім және мерзім қоспа. Жетіспесе «дерек жоқ» деп жаз. 80 сөзге дейін.\n'+json.dumps(facts)
        req=urllib.request.Request('http://localhost:11434/api/generate',json.dumps({'model':'qwen2.5:3b','prompt':prompt,'stream':False,'options':{'temperature':0,'seed':42}}).encode(),{'Content-Type':'application/json'})
        (root/f'draft-{sprint}.txt').write_text(json.load(urllib.request.urlopen(req,timeout=180))['response'])
(root/'sprint_facts.json').write_text(json.dumps(reports,indent=2))
print(reports)
