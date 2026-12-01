"""이전 UI 경로 마이그레이션용 보관 파일. 통합판에서는 실행하지 않는다."""
raise SystemExit("통합판에는 이미 UI 경로가 적용되어 있습니다. 이 도구는 이전 구조용으로 보관합니다.")
import argparse
import json
import re
from pathlib import Path

PAGES = ['start','signup','login','character','game','transition','ending','history','history_detail']
COMPONENTS = ['audio','dialogue','header','history_card','scene','score']
parser = argparse.ArgumentParser()
parser.add_argument('--apply', action='store_true')
args = parser.parse_args()
root = Path.cwd()
if not (root/'app.py').is_file() or not (root/'views').is_dir():
    parser.error('Run this script in src/frontend')

def locate(folder, name):
    files = [p for p in (root/folder).glob('*.py') if p.stem == name or re.fullmatch(r'(?:ui)?\d+_'+re.escape(name), p.stem, re.I)]
    if len(files)!=1:
        raise SystemExit(f'Cannot uniquely identify {folder}/{name}: {files}')
    if not files[0].stem.isidentifier():
        raise SystemExit(f'Rename {files[0].name} to start with ui before running.')
    return files[0].stem

mapping = {f'views.{n}':f'views.{locate("views",n)}' for n in PAGES}
mapping.update({f'components.{n}':f'components.{locate("components",n)}' for n in COMPONENTS})
mapping['css.design'] = 'css.'+locate('css','design')
changes = {}
for p in [*root.glob('*.py'),*(root/'views').glob('*.py'),*(root/'components').glob('*.py'),*(root/'css').glob('*.py')]:
    if p.name == Path(__file__).name: continue
    old = p.read_text(encoding='utf-8'); new=old
    for before, after in mapping.items():
        new=re.sub(r'(?m)^(\s*(?:from|import)\s+)(?:'+re.escape(before.split('.')[0])+r'\.(?:ui\d+_)?'+re.escape(before.split('.')[1])+r')(?=\s|$)',lambda m:m.group(1)+after,new)
    new=new.replace('assets/terms/', 'assets/ui02_terms/')
    if p.stem == mapping['css.design'].split('.')[1]:
        new=new.replace("'style.css'", "'ui00_style.css'").replace('"style.css"','"ui00_style.css"')
        page_map = dict(zip(['start','signup','login','characters','play','result','ending','history','history_detail'],[f'ui{i:02d}_{n}' for i,n in enumerate(PAGES,1)]))
        new,n=re.subn(r'(?m)^PAGE_FILES\s*=\s*\{[^}]*\}', 'PAGE_FILES = '+repr(page_map),new)
        if n != 1: raise SystemExit('Unexpected PAGE_FILES structure; edit design file manually.')
        new=new.replace("PAGE_FILES.get(page, 'start')", "PAGE_FILES.get(page, 'ui01_start')").replace('PAGE_FILES.get(page, "start")','PAGE_FILES.get(page, "ui01_start")')
    if new != old:
        compile(new,str(p),'exec'); changes[p]=new
p=root/'css/theme.json'; old=p.read_text(encoding='utf-8'); t=json.loads(old)
for k,v in list(t.get('backgrounds',{}).items()):
    known={'1':'07_EP.1_cafe.png','2':'07_EP.2_park.png','3':'07_EP.3_phoca1.png'}
    if k in known: t['backgrounds'][k]='assets/backgrounds/'+known[k]
for section, before, after in [('introductions','assets/introductions/','assets/ui06_introductions/'),('endings','assets/endings/','assets/ui09_endings/')]:
    for k,v in t.get(section,{}).items():
        if isinstance(v,str): t[section][k]=v.replace(before,after)
new=json.dumps(t,ensure_ascii=False,indent=2)+'\n'
if json.loads(old)!=t: changes[p]=new
for p,new in changes.items(): print(('UPDATE ' if args.apply else 'PLAN   ')+str(p.relative_to(root)))
if args.apply:
    from datetime import datetime
    backup=root.parent/('frontend_paths_backup_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    for p,new in changes.items():
        dest=backup/p.relative_to(root); dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(p.read_bytes()); p.write_text(new,encoding='utf-8')
    print('Backup:',backup)
else: print('No files changed. Run again with --apply to save.')
for section in ['backgrounds','profiles','characters','bgm','endings','introductions']:
    for k,v in t.get(section,{}).items():
        if isinstance(v,str) and not (root/v).is_file(): print('MISSING:',section,k,v)
