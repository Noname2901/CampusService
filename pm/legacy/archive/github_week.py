"""Weekly, read-only PR summary. GITHUB_REPOSITORY, GITHUB_TOKEN and local Ollama."""
import datetime as dt, json, os, urllib.request
from pathlib import Path
repo=os.environ.get('GITHUB_REPOSITORY','Noname2901/CampusService')
end=dt.datetime.now(dt.timezone.utc)
start=end-dt.timedelta(days=7)
headers={'Accept':'application/vnd.github+json','User-Agent':'CampusService-weekly'}
if os.getenv('GITHUB_TOKEN'):headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
items=[]
for page in range(1,1001):
    url=f'https://api.github.com/repos/{repo}/pulls?state=all&sort=updated&direction=desc&per_page=100&page={page}'
    chunk=json.load(urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=30))
    items.extend(chunk)
    if len(chunk)<100 or dt.datetime.fromisoformat(chunk[-1]['updated_at'].replace('Z','+00:00'))<start:break
merged=[{'id':i['number'],'url':i['html_url']} for i in items if i['merged_at'] and start<=dt.datetime.fromisoformat(i['merged_at'].replace('Z','+00:00'))<end]
facts={'window_start':start.isoformat(),'window_end':end.isoformat(),'merged_prs':merged,'count':len(merged),'deployments':None,'blockers':None}
Path('weekly-facts.json').write_text(json.dumps(facts,indent=2))
prompt='Қазақша 80 сөзге дейін статус жаз. Тек JSON дерегін қолдан. PR бірігуі deployment емес. Белгісіз мәнге «дерек жоқ» жаз. Сілтеме не мерзім ойлап қоспа. '+json.dumps(facts)
body=json.dumps({'model':'qwen2.5:3b','prompt':prompt,'stream':False,'options':{'temperature':0}}).encode()
req=urllib.request.Request('http://localhost:11434/api/generate',body,{'Content-Type':'application/json'})
Path('weekly-draft.txt').write_text(json.load(urllib.request.urlopen(req,timeout=180))['response'])
