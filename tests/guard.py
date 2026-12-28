"""Replay Claude Code hook payloads without a network or real user approval."""
import json, subprocess, sys, tempfile, shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    (p/'scripts').mkdir()
    shutil.copy(root/'scripts/sdd.py',p/'scripts')
    def event(ok, session='A', prompt=None, tool='Write', file='tasks.md', name='alpha', command=''):
        data=dict(session_id=session,cwd=tmp)
        if prompt is not None:
            data.update(hook_event_name='UserPromptSubmit',prompt=prompt)
        else:
            data.update(hook_event_name='PreToolUse',tool_name=tool,
                tool_input=dict(file_path=str(p/'openspec/changes'/name/file),command=command))
        r=subprocess.run([sys.executable,'scripts/sdd.py','hook'],cwd=p,input=json.dumps(data),capture_output=True,text=True)
        assert r.returncode==(0 if ok else 2),(data,r.stderr)
    a=p/'openspec/changes/alpha'
    a.mkdir(parents=True)
    doc=a/'proposal.md'
    draft='# 复核\n待决定：分数\n## Why\n发布\n## What Changes\n提交\n验收：80复核\n## Capabilities\nx\n## Impact\ny\n'
    doc.write_text(draft)
    event(True,prompt='/sdd 讨论 alpha 修改规则')
    event(True,file='proposal.md')
    event(False,prompt='/sdd 确认 alpha')
    event(False)
    doc.write_text(draft.replace('分数','无'))
    event(True,prompt='/sdd 讨论 alpha')
    event(True,prompt='你看着办吧')
    event(False)
    event(False,tool='Bash',command='echo ok > tasks.md')
    event(False,name='beta',tool='Read')
    event(False,name='beta')
    event(True,'B',prompt='/sdd 讨论 beta')
    event(False,'B',tool='Read')
    event(True,prompt='/sdd 确认 alpha')
    event(True)
    event(True,file='specs/review/spec.md')
    event(False,file='backup.md')
    doc.write_text(doc.read_text()+'改分')
    event(False)
    event(False,prompt='/sdd 确认 alpha 顺便改一下')
    event(False,prompt='/sdd 讨论 ../beta')
    event(False)
    (p/'.sdd-local/workspace').write_text('alpha')
    event(False,'C',prompt='/sdd 讨论 beta')
    print('PASS session isolation, explicit approval, stale version, path and shell checks')
