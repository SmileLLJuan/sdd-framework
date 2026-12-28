"""Run only against a fresh throwaway Git repo, never the user's code."""
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event

def git(path, *args, check=True):
    return subprocess.run(['git', '-c','user.name=Test','-c','user.email=test@example.invalid',
        '-c','commit.gpgsign=false','-C',str(path),*args],check=check,capture_output=True,text=True)

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    main = root/'main'
    main.mkdir()
    git(main,'init','-b','main')
    src = main/'review.py'
    src.write_text('threshold = 80\n')
    git(main,'add','review.py')
    git(main,'commit','-m','base')
    pool = ThreadPoolExecutor(2)
    def race(paths):
        read = Barrier(2,timeout=10)
        written = Event()
        def worker(i):
            file = paths[i]/'review.py'
            data = file.read_text()
            read.wait()
            if i:
                assert written.wait(10)
            file.write_text(data.replace('80',str(81+i)))
            written.set()
        list(pool.map(worker,[0,1]))
    race([main,main])
    assert src.read_text()=='threshold = 82\n'
    print('shared: 81 lost, 82 survives')
    dirs = [root/'release',root/'export']
    for p in dirs:
        git(main,'worktree','add','-b',p.name,str(p),'HEAD')
    race(dirs)
    for i,p in enumerate(dirs):
        assert (p/'review.py').read_text()==f'threshold = {81+i}\n'
        git(p,'commit','-am',p.name)
    assert src.read_text()=='threshold = 82\n'
    merge=git(dirs[0],'merge','--no-edit','export',check=False)
    assert merge.returncode==1 and 'UU review.py' in git(dirs[0],'status','--short').stdout
    print('worktrees: both versions intact, merge conflict visible')
    pool.shutdown()

    # Independent files merge cleanly even when their business decisions disagree.
    client, server = root/'client', root/'server'
    for p,score in [(client,80),(server,81)]:
        git(main,'worktree','add','-b',p.name,str(p),'HEAD')
        (p/(p.name+'.py')).write_text(f'auto_publish_from = {score}\n')
        git(p,'add',p.name+'.py')
        git(p,'commit','-m',p.name)
    git(client,'merge','--no-edit','server')
    def auto(role, score):
        return score >= int((client/(role+'.py')).read_text().split('=')[1])
    mismatch = [i for i in (79,80,81) if auto('client',i)!=auto('server',i)]
    assert mismatch == [80]
    print('clean merge: client/server disagree at',mismatch)
