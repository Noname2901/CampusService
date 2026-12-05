"""Compare metric claims in generated briefs against the frozen facts."""
import json,re
from pathlib import Path
root=Path(__file__).resolve().parent
facts=json.loads((root/'sprint_facts.json').read_text())
for row in facts:
    s=row['sprint']
    for version in (1,2):
        draft=(root / f'status-{s}-v{version}.txt').read_text()
        expected={'Аяқталды':row['count'],'Цикл':row['cycle'],'Ревью':row['review'],'WIP':row['wip'],'Қалдық':row['carry']}
        failed=[k for k,v in expected.items() if not re.search(k+r'\s*—\s*'+re.escape(str(v).replace('.',','))+r'(?![\d,])',draft)]
        if set(re.findall(r'#\d+',draft))!=set(row['done']):failed.append('ID')
        print(s,version,'errors',failed)
