"""Local planning guard. Receipts never travel with a checkout."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / '.sdd-local'
ID = r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*'
CHANGES = ROOT / 'openspec/changes'

def require(cond, reason):
    if not cond:
        raise ValueError(reason)

def bound():
    file = STATE/'workspace'
    return file.read_text().strip() if file.exists() else ''

def target(name):
    require(re.fullmatch(ID,name) and name!='archive','需求编号无效')
    require(bound() in ('',name),'该工作目录已绑定其他需求')
    folder = CHANGES/name
    require(folder.resolve()==folder,'不接受链接目录')
    return folder

def receipt(name):
    return STATE/(name+'.approval')

def revision(name):
    file = target(name)/'proposal.md'
    require(file.is_file() and file.resolve()==file,'缺少独立提案')
    text = file.read_text()
    require(all(re.search('^## '+k+r'\b',text,re.M) for k in ('Why','What Changes','Capabilities','Impact')), '缺少提案章节')
    require(len(re.findall(r'^待决定[：:].*$',text,re.M))==1 and
            re.search(r'^待决定[：:] *无 *$',text,re.M),'仍有待决定项，或缺少单独一行“待决定：无”')
    require('？' not in text and not re.search('待定|待澄清|待讨论|TBD|TODO',text),'提案仍有问题未解决')
    require(re.search(r'^## What Changes[^\n]*\n(?:(?!^## ).)*?\S',text,re.M|re.S) and
            re.search(r'^验收[：:]\s*\S',text,re.M),'缺少行为或验收示例')
    return hashlib.sha256(file.read_bytes()).hexdigest()

def check(name):
    digest=revision(name)
    require(receipt(name).exists() and receipt(name).read_text()==digest,'该版本未确认或已变化，请重新核对')
    return digest

def approve(name, answer):
    require(answer=='确认 '+name,'请明确输入 确认 '+name)
    digest=revision(name)
    receipt(name).write_text(digest)
    print('已确认 '+name+' '+digest[:10])

def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args],text=True).strip()

def isolate(name):
    folder=target(name)
    require(not bound(),'请从主目录启动隔离')
    require(folder.is_dir(),'需求不存在')
    require(git('rev-parse','--show-toplevel')==str(ROOT),'请从独立项目根使用')
    require(not git('status','--porcelain'),'请先保存并提交当前项目，再从已提交版本隔离')
    out=ROOT.with_name(ROOT.name+'--'+name)
    require(not out.exists(),'工作目录已存在，拒绝覆盖')
    git('worktree','add','-b','codex/'+name,str(out),'HEAD')
    state=out/'.sdd-local'
    state.mkdir(exist_ok=True)
    (state/'workspace').write_text(name)
    print(out)

def hook(event):
    session=STATE/('session-'+hashlib.sha256(event['session_id'].encode()).hexdigest())
    if event['hook_event_name']=='UserPromptSubmit':
        prompt=event['prompt'].strip()
        match=re.fullmatch(r'(?:/sdd\s+)?(新建|讨论|确认)\s+('+ID+r')(?:\s+([\s\S]+))?',prompt)
        if not match:
            if prompt.startswith('/sdd'):
                session.write_text('blocked')
                require(not any('/' in t or '..' in t for t in prompt.split()[1:3]),'编号不能是路径')
            return
        mode,name,extra=match.groups()
        session.write_text('blocked')
        target(name)
        if mode=='确认':
            require(not extra,'请先讨论修改，确认需单独发送')
            approve(name,'确认 '+name)
        session.write_text(name)
        return
    name=session.read_text() if session.exists() else bound()
    if not name:
        return
    tool=event['tool_name']
    data=event['tool_input']
    if tool=='Bash':
        cmd=data['command'].strip()
        if not session.exists():
            return
        require(name!='blocked' and re.fullmatch(
            r'(?:node_modules/\.bin/openspec (?:new change '+name+'|validate '+name+' --strict|status --change '+name+'|instructions (?:proposal|specs|design|tasks) --change '+name+')|python3 scripts/sdd.py check '+name+')',cmd),
            '规划会话仅允许当前需求的 OpenSpec 命令和确认检查；其他工作请开新会话')
        return
    path=data.get('file_path') or data.get('notebook_path') or data.get('path') or '.'
    file=(Path(event.get('cwd',str(ROOT)))/path).resolve()
    read=tool in ('Read','Glob','Grep')
    if read and file==CHANGES and tool=='Glob' and data.get('pattern') in ('*','*/'):
        return
    require(name!='blocked','先用 /sdd 讨论 <编号> 指明目标')
    folder=target(name)
    if CHANGES in file.parents or file==CHANGES:
        require(file==folder or folder in file.parents,'禁止跨需求读写')
    if read:
        if tool in ('Glob','Grep'):
            require(file!=ROOT and file!=CHANGES.parent and '..' not in data.get('pattern',''),'请指定当前需求或主规格目录')
        return
    if not session.exists():
        return
    require(folder in file.parents,'规划仅允许修改当前需求文档')
    rel=file.relative_to(folder).as_posix()
    if rel=='proposal.md':
        receipt(name).unlink(missing_ok=True)
        return
    require(rel in ('design.md','tasks.md') or re.fullmatch('specs/('+ID+'/)+spec.md',rel),'禁止额外计划副本')
    check(name)

def main():
    STATE.mkdir(exist_ok=True)
    action,*args=sys.argv[1:]
    if action=='hook':
        hook(json.load(sys.stdin))
    elif action=='isolate':
        isolate(*args)
    elif action=='check':
        print('有效确认',check(*args)[:10])
    elif action=='approve':
        name,=args
        require(sys.stdin.isatty(),'仅允许本人在交互终端确认')
        digest=revision(name)
        print((target(name)/'proposal.md').read_text())
        answer=input('核对后输入 确认 '+name+' ：')
        require(digest==revision(name),'阅读期间提案变化')
        approve(name,answer)
    else:
        raise ValueError('用法: python3 scripts/sdd.py check|isolate|approve ID')

if __name__=='__main__':
    try:
        main()
    except Exception as e:
        print(str(e),file=sys.stderr)
        sys.exit(2)
