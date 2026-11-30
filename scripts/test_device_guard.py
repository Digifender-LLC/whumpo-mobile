"""Regression check: the System UI ANR Wait tap is focus-guarded on the device in the same shell command.
Runs the exact guard command with fake dumpsys/input binaries; no device needed. Usage: python3 scripts/test_device_guard.py"""
import os,subprocess,sys,tempfile,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import device
REAL_ADB=device.adb;REAL_TAP=device.tap;REAL_GUARDED_TAP=device.guarded_tap;REAL_FOCUS_LINE=device.focus_line
DIALOG='  mCurrentFocus=Window{1a2b3c u0 Application Not Responding: com.android.systemui}'
APP='  mCurrentFocus=Window{9f8e7d u0 com.whumpo.expomock/com.whumpo.expomock.MainActivity}'
def display(i,*focus):return '\n'.join(['  Display: mDisplayId=%d'%i,*focus])
TIMEOUT='*** SERVICE window DUMP TIMEOUT (10000ms) EXPIRED ***'
def run(focus_now,exit_input=0,exit_dumpsys=0):
 with tempfile.TemporaryDirectory() as d:
  b=Path(d)/'bin';b.mkdir();log=Path(d)/'taps'
  dump=focus_now if 'mDisplayId=' in focus_now else display(0,focus_now) if focus_now else display(0)
  (b/'dumpsys').write_text("#!/bin/sh\ncat <<'DUMPEOF'\n%s\nDUMPEOF\nexit %d\n"%(dump,exit_dumpsys));(b/'input').write_text('#!/bin/sh\necho "$@" >> %s\nexit %d\n'%(log,exit_input))
  for f in b.iterdir():f.chmod(0o755)
  def fake_adb(*a,attempts=4,deadline=None):
   assert a[0]=='shell' and attempts==1,'tap must be one shell command, single attempt'
   subprocess.run(['/bin/sh','-c',a[1]],check=True,env={**os.environ,'PATH':str(b)+os.pathsep+os.environ['PATH']})
  device.adb=fake_adb;device.time=types.SimpleNamespace(sleep=lambda s:None)
  try:r=REAL_GUARDED_TAP(10,20,DIALOG)
  except subprocess.CalledProcessError as e:r=e.returncode
  return r,log.read_text() if log.exists() else ''
assert run(DIALOG)==(True,'tap 10 20\n')
assert run(APP)==(False,''),'focus lost to the app must send zero input'
r,t=run('');assert r==device.GUARD_DUMP_FAILED and t=='','missing focus line must send zero input'
r,t=run(DIALOG,exit_input=1);assert r==1 and t=='tap 10 20\n','tap error propagates, no replay'
r,t=run(DIALOG,exit_dumpsys=1);assert r==device.GUARD_DUMP_FAILED and t=='','failing dumpsys that prints the matching line must send zero input'
# settle_system_ui(): exactly one injection while the same ANR window stays focused; fails at the deadline
from xml.etree import ElementTree as ET
# Each settle_system_ui() call below is an independent scenario unless KEEP is set: the production set of tapped windows lives for the whole process.
KEEP=[False];_real_settle=device.settle_system_ui
def _isolated_settle(*a,**k):
 if not KEEP[0]:device._TAPPED_ANR.clear()
 return _real_settle(*a,**k)
device.settle_system_ui=_isolated_settle
def settle(focus_seq,tap_ok=None,keep=False):
 KEEP[0]=keep
 taps=[];clock=[0.0];seq=iter(focus_seq);tap_ok=iter(tap_ok) if tap_ok is not None else None
 tree=ET.fromstring('<hierarchy><node package="android" resource-id="android:id/alertTitle" text="System UI isn\'t responding" bounds="[0,0][9,9]"/><node package="android" resource-id="android:id/aerr_wait" bounds="[10,10][30,30]"/></hierarchy>')
 device.time=types.SimpleNamespace(sleep=lambda s:clock.__setitem__(0,clock[0]+s),time=lambda:clock[0],monotonic=lambda:clock[0],time_ns=lambda:0)
 device.focus_line=lambda d=None:next(seq,DIALOG)
 device.fresh_tree=lambda p,d=None:tree
 device.guarded_tap=lambda x,y,f,d=None:(next(tap_ok,True) if tap_ok is not None else True) and (taps.append((x,y,f)) or True)
 device.adb=lambda *a,**k:''
 device.OUT=Path(tempfile.mkdtemp())
 try:device.settle_system_ui(timeout=30);err=None
 except AssertionError as e:err=str(e)
 return taps,err
taps,err=settle([DIALOG]*40);assert len(taps)==1 and err and 'did not clear' in err,'one injection only for a persisting window'
taps,err=settle([DIALOG,DIALOG,APP]);assert len(taps)==1 and err is None
DIALOG_B='  mCurrentFocus=Window{4d5e6f u0 Application Not Responding: com.android.systemui}'
taps,err=settle([DIALOG,DIALOG_B,DIALOG,DIALOG]);assert [t[2] for t in taps]==[DIALOG,DIALOG_B],'A->B->A must not re-tap A: '+str(taps)
taps,err=settle([DIALOG,DIALOG_B,DIALOG,DIALOG_B,DIALOG]*10);assert len(taps)==2 and err and 'did not clear' in err
NULL='  mCurrentFocus=null'
# ANR -> Wait tap -> null focus -> the SAME ANR window: null is not recovery; the window is not tapped twice and the run fails at the deadline
taps,err=settle([DIALOG,NULL,DIALOG]+[NULL,DIALOG]*30);assert len(taps)==1 and err and 'did not clear' in err,'null gap then same ANR: one tap, fail at deadline: '+str((taps,err))
taps,err=settle([DIALOG,NULL]+[NULL]*60);assert len(taps)==1 and err and 'did not clear' in err,'null focus alone must not claim recovery'
taps,err=settle([DIALOG,NULL,NULL,APP]);assert len(taps)==1 and err is None,'recovery only once a concrete non-ANR focus arrives'
taps,err=settle([DIALOG,NULL,DIALOG,NULL,APP]);assert len(taps)==1 and err is None,'same ANR flicker then concrete app focus recovers without a second tap'
taps,err=settle([NULL]);assert taps==[] and err is None,'null focus with no ANR seen keeps the previous behaviour (nothing to recover from)'
# ANR -> guarded tap skipped (focus moved) -> null focus -> the SAME ANR: an ANR was observed, so null is never recovery even though nothing was tapped
taps,err=settle([DIALOG,NULL,DIALOG]+[NULL,DIALOG]*30,tap_ok=[False]);assert err and 'did not clear' in err,'skipped tap then null must not return success: '+str((taps,err))
taps,err=settle([DIALOG,NULL,NULL]+[NULL]*60,tap_ok=[False]);assert taps==[] and err and 'did not clear' in err,'ANR seen, tap skipped, null forever: fails at the deadline'
taps,err=settle([DIALOG,NULL,APP],tap_ok=[False]);assert taps==[] and err is None,'skipped tap then a concrete non-ANR focus recovers'
# two successive settle_system_ui() calls (successive launches) never send two Wait taps to the same window token
taps,err=settle([DIALOG,APP]);assert len(taps)==1 and err is None
taps,err=settle([DIALOG]*40,keep=True);assert taps==[] and err and 'did not clear' in err,'second call, same window: no second tap: '+str((taps,err))
taps,err=settle([DIALOG_B,APP],keep=True);assert [t[2] for t in taps]==[DIALOG_B] and err is None,'a different ANR window is still handled in a later call'
KEEP[0]=False
assert device.concrete_focus(APP) and device.concrete_focus(DIALOG) and not device.concrete_focus(NULL) and not device.concrete_focus('  mCurrentFocus=Window{}')
# a partial dump carrying a service timeout marker must never authorize a tap, even when it exits 0 and shows the expected focus
r,t=run(DIALOG+'\n'+TIMEOUT);assert r==device.GUARD_DUMP_FAILED and t=='','timeout marker after matching focus line: zero taps'
r,t=run(TIMEOUT+'\n'+DIALOG);assert r==device.GUARD_DUMP_FAILED and t=='','timeout marker before matching focus line: zero taps'
device.adb=lambda *a,**k:display(0,DIALOG)+'\n'+TIMEOUT
try:REAL_FOCUS_LINE();raise SystemExit('focus_line accepted a timed-out dump')
except RuntimeError:pass
# multi-display: the focus record of the default display decides, identically for the host read and the device guard
CONFLICT=display(0,APP)+'\n'+display(1,DIALOG)
r,t=run(CONFLICT);assert (r,t)==(False,''),'dialog focused only on another display: zero taps'
r,t=run(display(1,DIALOG)+'\n'+display(0,APP));assert (r,t)==(False,''),'other display first, app focus on default: zero taps'
r,t=run(display(1,APP)+'\n'+display(0,DIALOG));assert (r,t)==(True,'tap 10 20\n'),'default-display dialog focus taps even when another display is listed first'
r,t=run(display(0,APP,DIALOG));assert r==device.GUARD_DUMP_FAILED and t=='','conflicting records on the default display: zero taps'
r,t=run(display(0,APP)+'\n'+display(0,DIALOG));assert r==device.GUARD_DUMP_FAILED and t=='','conflicting default-display sections: zero taps'
r,t=run(display(1,DIALOG));assert r==device.GUARD_DUMP_FAILED and t=='','no default-display section: zero taps'
r,t=run(display(0,DIALOG,DIALOG));assert (r,t)==(True,'tap 10 20\n'),'identical duplicate records are not ambiguous'
r,t=run(display(10,DIALOG)+'\n'+display(0,APP));assert (r,t)==(False,''),'display 10 is not display 0'
assert device.default_display_focus(CONFLICT)==APP
for bad in (display(0,APP,DIALOG),display(1,DIALOG),''):
 try:device.default_display_focus(bad);raise SystemExit('host focus read accepted ambiguous/missing focus')
 except RuntimeError:pass
# continuation: device-free split check; it must not clear app data nor touch the full-flow report
import verify_flow_continuation as vc
src=(Path(vc.root)/'scripts/verify_flow.py').read_text();pre,tail=vc.split_source(src)
assert 'flow-verification.json' not in pre+tail and "'pm','clear'" not in pre+tail and 'unlink' not in pre+tail
assert vc.FINAL_STEP not in tail and "'pm','clear'" in src
# python -O strips asserts: split_source must still refuse reformatted/duplicated/misordered markers before returning anything
for bad in (src.replace(vc.FULL_REPORT+'.unlink',vc.FULL_REPORT+' .unlink'),src+'\n'+vc.RESUME_AT,src.replace(vc.RESUME_AT,''),src+'\nprint(1)',src.replace(vc.FINAL_STEP,'')):
 try:vc.split_source(bad);raise SystemExit('split_source accepted a changed layout')
 except vc.SplitError:pass
r=subprocess.run([sys.executable,'-O','-c','import sys;sys.path.insert(0,%r);import verify_flow_continuation as v;s=open(v.root/"scripts/verify_flow.py").read().replace(v.FULL_REPORT+".unlink",v.FULL_REPORT+" .unlink")\ntry:v.split_source(s);print("ACCEPTED")\nexcept v.SplitError:print("REFUSED")'%str(Path(__file__).resolve().parent)],capture_output=True,text=True)
assert r.stdout.strip()=='REFUSED','optimized mode must refuse: '+r.stdout+r.stderr
# continuation main(): an earlier pass is invalidated before any device action and not recreated by a failing rerun
import json,tempfile
d=Path(tempfile.mkdtemp());(d/'scripts').mkdir();(d/'artifacts').mkdir();(d/'scripts/verify_flow.py').write_text(src);(d/'artifacts/v11-flow-continuation.json').write_text('{"passed": true}');(d/'artifacts/flow-verification.json').write_text('{"passed": true}')
vc.root=vc.OUT=d
import builtins
real_exec=builtins.exec
def boom(code,scope):
 assert not (d/'artifacts/v11-flow-continuation.json').exists(),'stale pass must be gone before the prefix runs'
 raise RuntimeError('device unavailable')
vc.exec=boom
try:vc.main();raise SystemExit('main should fail')
except RuntimeError:pass
assert not (d/'artifacts/v11-flow-continuation.json').exists() and (d/'artifacts/flow-verification.json').exists()
# a rejected split (and a failure at the final print) must not leave or create a passing continuation report; full-flow report untouched
def fresh(source):
 d=Path(tempfile.mkdtemp());(d/'scripts').mkdir();(d/'artifacts').mkdir();(d/'scripts/verify_flow.py').write_text(source)
 (d/'artifacts/v11-flow-continuation.json').write_text('{"passed": true}');(d/'artifacts/flow-verification.json').write_text('{"passed": true, "full": 1}');return d
# custom evidence root: the checkout's continuation report is never deleted or written (refused/failed run leaves it intact)
ck=fresh(src);ev=Path(tempfile.mkdtemp());vc.root=ck;vc.OUT=ev
vc.exec=boom_ev=lambda code,scope:(_ for _ in ()).throw(RuntimeError('device unavailable'))
try:vc.main();raise SystemExit('main should fail')
except RuntimeError:pass
assert (ck/'artifacts/v11-flow-continuation.json').read_text()=='{"passed": true}','custom root must not delete the checkout report'
assert not (ev/'artifacts/v11-flow-continuation.json').exists()
d=fresh(src.replace(vc.RESUME_AT,''));vc.root=vc.OUT=d
try:vc.main();raise SystemExit('main accepted a broken split')
except vc.SplitError:pass
assert not (d/'artifacts/v11-flow-continuation.json').exists() and json.loads((d/'artifacts/flow-verification.json').read_text())['full']==1
d=fresh(src);vc.root=vc.OUT=d
fake={'log':[],'shot':lambda *a:None,'tap':lambda *a:None,'check':lambda *a:None}
vc.exec=lambda code,scope:scope.update(fake) if code is not None and scope.get('__file__') and 'log' not in scope else None
real_print=builtins.print
def broken_print(*a,**k):raise BrokenPipeError()
vc.print=broken_print
try:vc.main();raise SystemExit('main ignored BrokenPipe')
except BrokenPipeError:pass
assert not (d/'artifacts/v11-flow-continuation.json').exists(),'BrokenPipe at the final print must not leave a pass'
del vc.print
vc.print=lambda *a,**k:None
vc.main();r=json.loads((d/'artifacts/v11-flow-continuation.json').read_text())
assert r['passed'] is True and r['scope']==vc.SCOPE and not list(d.glob('artifacts/*.tmp')) and json.loads((d/'artifacts/flow-verification.json').read_text())['full']==1
# focus parsers are bounded to the display section: a later top-level WindowManager header ends it
LATE='WINDOW MANAGER LAST ANR (dumpsys window lastanr)\n'+DIALOG
r,t=run(display(0)+'\n'+LATE);assert r==device.GUARD_DUMP_FAILED and t=='','focus after the next top-level header, none in display 0: zero taps'
r,t=run(display(0,APP)+'\n'+LATE);assert (r,t)==(False,''),'out-of-section matching record must not override display-0 focus'
try:device.default_display_focus(display(0)+'\n'+LATE);raise SystemExit('host parser read focus outside the display section')
except RuntimeError:pass
assert device.default_display_focus(display(0,DIALOG)+'\n'+LATE)==DIALOG
# monotonic deadline: a hierarchy that arrives late is rejected and click() sends no input
clk=[0.0];device.time=types.SimpleNamespace(sleep=lambda s:None,time=lambda:clk[0],monotonic=lambda:clk[0],time_ns=lambda:0)
def slow_tree(p,deadline=None):clk[0]+=45;return ET.fromstring('<hierarchy><node text="Go" bounds="[0,0][10,10]"/></hierarchy>')
device.fresh_tree=slow_tree;sent=[];device.tap=lambda *a,**k:sent.append(a)
try:device.click('Go',True,timeout=30);raise SystemExit('late hierarchy accepted')
except TimeoutError:pass
assert sent==[],'no input after the deadline'
try:device._budget(5.0,10)
except TimeoutError:pass
else:raise SystemExit('_budget ignored an expired deadline')
assert device._budget(100.0,10)==10 and device._budget(clk[0]+3,10)==3
# reconnect crossing the deadline: the hierarchy arrived in time, ADB reconnect consumed the rest; no input may be sent
import subprocess as sp
clk[0]=0.0;calls=[]
def fake_run(cmd,**k):clk[0]+=2;calls.append(cmd)  # each reconnect costs 2s
class _SP:
 DEVNULL=sp.DEVNULL;STDOUT=sp.STDOUT;CalledProcessError=sp.CalledProcessError;TimeoutExpired=sp.TimeoutExpired;run=staticmethod(fake_run)
 @staticmethod
 def check_output(cmd,**k):calls.append(cmd);return ''
device.subprocess=_SP;device.adb=REAL_ADB;device.tap=REAL_TAP
def late_tree(p,deadline=None):clk[0]=29.0;return ET.fromstring('<hierarchy><node text="Go" bounds="[0,0][10,10]"/></hierarchy>')
device.fresh_tree=late_tree
try:device.click('Go',True,timeout=30);raise SystemExit('tap sent after reconnect crossed the deadline')
except TimeoutError:pass
assert not any('input' in c for c in calls),'no input after the reconnect crossed the deadline: '+str(calls)
# retry sleeps are capped to the remaining budget
slept=[];device.time=types.SimpleNamespace(sleep=slept.append,time=lambda:clk[0],monotonic=lambda:clk[0],time_ns=lambda:0)
clk[0]=29.9
def failing_tree(p,deadline=None):raise RuntimeError('dump failed')
device.fresh_tree=failing_tree
try:device.nodes(deadline=30.0)
except RuntimeError:pass
assert slept and max(slept)<=0.1+1e-9,'retry sleep exceeded the remaining budget: '+str(slept)
# settle_system_ui: a hierarchy that arrives after the deadline is never tapped
clk[0]=0.0;taps=[]
device.time=types.SimpleNamespace(sleep=lambda s:None,time=lambda:clk[0],monotonic=lambda:clk[0],time_ns=lambda:0)
device.adb=lambda *a,**k:''
device.focus_line=lambda d=None:DIALOG
def late_anr(p,d=None):
 clk[0]=121.0
 return ET.fromstring('<hierarchy><node package="android" resource-id="android:id/alertTitle" text="System UI isn\'t responding" bounds="[0,0][9,9]"/><node package="android" resource-id="android:id/aerr_wait" bounds="[10,10][30,30]"/></hierarchy>')
device.fresh_tree=late_anr;device.guarded_tap=lambda *a,**k:taps.append(a) or True;device.OUT=Path(tempfile.mkdtemp())
try:device.settle_system_ui(timeout=120);raise SystemExit('settle accepted an expired hierarchy')
except TimeoutError:pass
assert taps==[],'no Wait tap after the deadline'
# exact dialog identity: a look-alike title or missing title never taps
def settle_with(xml):
 taps=[];device.time=types.SimpleNamespace(sleep=lambda s:None,time=lambda:0.0,monotonic=lambda:0.0,time_ns=lambda:0)
 device.focus_line=lambda d=None:DIALOG;device.fresh_tree=lambda p,d=None:ET.fromstring(xml);device.guarded_tap=lambda *a,**k:taps.append(a) or True;device.adb=lambda *a,**k:''
 try:device.settle_system_ui(timeout=5)
 except (AssertionError,TimeoutError):pass
 return taps
W='<node package="android" resource-id="android:id/aerr_wait" bounds="[10,10][30,30]"/>'
T=lambda x:'<hierarchy><node package="android" resource-id="android:id/alertTitle" text="%s" bounds="[0,0][9,9]"/>%s</hierarchy>'%(x,W)
assert settle_with(T("System UI Monitor isn't responding"))==[] and settle_with(T('Other'))==[]
assert settle_with('<hierarchy>'+W+'</hierarchy>')==[],'no System UI text at all: zero taps'
assert settle_with(T("System UI isn't responding").replace('</hierarchy>',W+'</hierarchy>'))==[],'two Wait buttons: zero taps'
# ANR clears right after the Wait tap: no fixed sleeps, so success is reported even when the tap lands near the deadline
clk=[118.8];seq=iter([DIALOG,APP]);taps=[]
device.time=types.SimpleNamespace(sleep=lambda s:clk.__setitem__(0,clk[0]+s),time=lambda:clk[0],monotonic=lambda:clk[0],time_ns=lambda:0)
device.focus_line=lambda d=None:next(seq);device.fresh_tree=lambda p,d=None:ET.fromstring(T("System UI isn't responding"));device.guarded_tap=lambda *a,**k:taps.append(a) or True
clk[0]=0.0;seq=iter([DIALOG,APP]);taps.clear()
orig_fresh=device.fresh_tree
def near(p,d=None):clk[0]=118.8;return orig_fresh(p,d)
device.fresh_tree=near;device.settle_system_ui(timeout=120)
assert len(taps)==1 and clk[0]<120,'cleared focus after the tap must pass without fixed sleeps'
# python -O: assertions are stripped, explicit checks must still keep zero input
code=r"""
import sys,types
sys.path.insert(0,%r)
import device
from xml.etree import ElementTree as ET
taps=[]
device.time=types.SimpleNamespace(sleep=lambda s:None,time=lambda:0.0,monotonic=lambda:0.0,time_ns=lambda:0)
device.focus_line=lambda d=None:%r
device.fresh_tree=lambda p,d=None:ET.fromstring('<hierarchy><node package="android" resource-id="android:id/aerr_wait" bounds="[10,10][30,30]"/></hierarchy>')
device.guarded_tap=lambda *a,**k:taps.append(a) or True
device.adb=lambda *a,**k:''
import tempfile,pathlib;device.OUT=pathlib.Path(tempfile.mkdtemp())
try:device.settle_system_ui(timeout=5)
except Exception:pass
print(len(taps))
"""%(str(Path(__file__).resolve().parent),DIALOG)
for flags in ([],['-O']):
 r=subprocess.run([sys.executable,*flags,'-c',code],capture_output=True,text=True);assert r.stdout.strip()=='0','taps sent with flags %s: %s%s'%(flags,r.stdout,r.stderr)
# focus lookup that returns a concrete window AFTER the deadline is not recovery (fake clock: one Wait tap, then 1.01s on a 1.00s deadline)
def late_focus(first_then):
 clock=[0.0];taps=[];seq=iter(first_then)
 tree=ET.fromstring('<hierarchy><node package="android" resource-id="android:id/alertTitle" text="System UI isn\'t responding" bounds="[0,0][9,9]"/><node package="android" resource-id="android:id/aerr_wait" bounds="[10,10][30,30]"/></hierarchy>')
 device.time=types.SimpleNamespace(sleep=lambda s:clock.__setitem__(0,clock[0]+s),time=lambda:clock[0],monotonic=lambda:clock[0],time_ns=lambda:0)
 def fl(d=None):
  line=next(seq)
  if taps:clock[0]=1.01 # the post-tap lookup is slow and finishes after the deadline
  return line
 device.focus_line=fl;device.fresh_tree=lambda p,d=None:tree;device.adb=lambda *a,**k:''
 device.guarded_tap=lambda x,y,f,d=None:taps.append((x,y,f)) or True
 device.OUT=Path(tempfile.mkdtemp())
 try:device.settle_system_ui(timeout=1.0);err=None
 except (AssertionError,TimeoutError) as e:err=e
 return taps,err
taps,err=late_focus([DIALOG,APP]);assert len(taps)==1 and isinstance(err,TimeoutError) and 'after the deadline' in str(err),'late concrete focus must be rejected: '+repr((taps,err))
# endpoints: defaults preserved, custom endpoints configured through the environment and refused without proof of ownership
code=r"""
import sys,os
sys.path.insert(0,%r)
import device
print(device.ADB_PORT,device.CONSOLE_PORT,device.TRANSPORT_PORT,device.METRO_PORT,device.SERIAL,device.CUSTOM_ENDPOINT,device.OUT==device.ROOT,os.environ['ANDROID_ADB_SERVER_PORT'])
"""%str(Path(__file__).resolve().parent)
def endpoint_env(**env):
 base={k:v for k,v in os.environ.items() if not k.startswith('WHUMPO_')}
 return subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,env={**base,**env})
r=endpoint_env();assert r.stdout.split()==['5619','5620','5621','8619','localhost:5621','False','True','5619'],r.stdout+r.stderr
r=endpoint_env(WHUMPO_ADB_PORT='5639',WHUMPO_EMULATOR_CONSOLE_PORT='5630',WHUMPO_EMULATOR_TRANSPORT_PORT='5631',WHUMPO_METRO_PORT='8629',WHUMPO_EVIDENCE_ROOT=tempfile.mkdtemp())
assert r.stdout.split()[:6]==['5639','5630','5631','8629','localhost:5631','True'] and r.stdout.split()[6:]==['False','5639'],r.stdout+r.stderr
assert endpoint_env(WHUMPO_METRO_PORT='abc').returncode!=0
import importlib,socket
importlib.reload(device)
# verify_endpoint: custom endpoint without token, with another process' token, or on a shared port never reaches the device
device.OUT=Path(tempfile.mkdtemp());device.CUSTOM_ENDPOINT=True;device.ADB_PORT,device.CONSOLE_PORT,device.TRANSPORT_PORT,device.METRO_PORT=5639,5630,5631,8629
os.environ.pop('WHUMPO_EMULATOR_PID',None)
def refused(**k):
 try:device.verify_endpoint(**k)
 except PermissionError:return True
 return False
assert refused(),'no ownership token'
assert refused(pid=os.getpid()),'a pid that does not own the console/transport ports'
srv=[socket.socket() for _ in range(2)];[x.bind(('127.0.0.1',0)) for x in srv];[x.listen() for x in srv]
device.CONSOLE_PORT,device.TRANSPORT_PORT=[x.getsockname()[1] for x in srv]
assert refused(pid=os.getpid()),'owns both ports but was not started with -port <console>'
real_run=device.subprocess.run
class R:stdout=''
def fake_run(cmd,**k):
 if cmd[0]=='ps':r=R();r.stdout='emulator -avd x -port %d -read-only\n'%device.CONSOLE_PORT;return r
 return real_run(cmd,**k)
FAKE_ADB=4242
def fake_run(cmd,**k):
 if cmd[0]=='ps':
  r=R();r.stdout='/sdk/platform-tools/adb -L tcp:5639 fork-server server --reply-fd 4\n' if cmd[2]==str(FAKE_ADB) else 'emulator -avd x -port %d -read-only\n'%device.CONSOLE_PORT;return r
 return real_run(cmd,**k)
real_listeners=device._listener_pids
device._listener_pids=lambda port,deadline=None:{FAKE_ADB} if port==5639 else real_listeners(port,deadline) # never probe the real adb port: a qualification run may hold it
os.environ['WHUMPO_ADB_PID']=str(FAKE_ADB)
device.subprocess=types.SimpleNamespace(**{**vars(subprocess),'run':fake_run})
assert device.verify_endpoint(pid=os.getpid())==os.getpid()
assert refused(pid=os.getpid(),adb_pid=os.getpid()),'adb pid equal to the emulator pid'
os.environ.pop('WHUMPO_ADB_PID');assert refused(pid=os.getpid()),'no adb ownership token';os.environ['WHUMPO_ADB_PID']=str(FAKE_ADB)
device.ADB_PORT=5037;assert refused(pid=os.getpid()),'shared adb server port'
device.ADB_PORT=5639;device.METRO_PORT=5639;assert refused(pid=os.getpid()),'colliding ports'
# adb() verifies before any device call and before pm clear / settings can run
device.METRO_PORT=8629;device.subprocess=subprocess;device.CONSOLE_PORT,device.TRANSPORT_PORT=5630,5631
calls=[];device.subprocess=types.SimpleNamespace(**{**vars(subprocess),'run':lambda *a,**k:calls.append(a) or R(),'check_output':lambda *a,**k:calls.append(a) or ''})
try:device.adb('shell','pm','clear',device.APP_ID);raise SystemExit('adb ran against an unverified endpoint')
except PermissionError:pass
assert calls==[],'no adb/connect subprocess before ownership is verified'

# partial override (only Metro moved, reserved adb/console/transport kept) is refused before ANY subprocess, even with an emulator pid
device.OUT=Path(tempfile.mkdtemp());device.CUSTOM_ENDPOINT=True;device.ADB_PORT,device.CONSOLE_PORT,device.TRANSPORT_PORT,device.METRO_PORT=5619,5620,5621,8629
calls=[];device.subprocess=types.SimpleNamespace(**{**vars(subprocess),'run':lambda *a,**k:calls.append(a) or R(),'check_output':lambda *a,**k:calls.append(a) or ''})
for pid in (None,os.getpid()):
 if pid:os.environ['WHUMPO_EMULATOR_PID']=str(pid)
 try:device.adb('shell','pm','clear',device.APP_ID);raise SystemExit('partial override reached adb')
 except PermissionError as e:assert 'reserved' in str(e) or 'WHUMPO_EMULATOR_PID' in str(e),e
 assert calls==[],'no adb, lsof or ps subprocess for a partial override: %s'%calls
for ports in ((5639,5630,5631,5619),(5639,5630,5631,5037),(5639,5630,5600,8629)):
 device.ADB_PORT,device.CONSOLE_PORT,device.TRANSPORT_PORT,device.METRO_PORT=ports
 try:device.verify_endpoint(pid=os.getpid());raise SystemExit('reserved port accepted: %s'%(ports,))
 except PermissionError:pass
assert calls==[]
# ownership is re-proved on every adb() call and between reconnect and command; a listener that changes owners stops before adb runs
device.ADB_PORT,device.CONSOLE_PORT,device.TRANSPORT_PORT,device.METRO_PORT=5639,5630,5631,8629
me=os.getpid();owners={5630:{me},5631:{me},5639:{4242}};ran=[];os.environ['WHUMPO_ADB_PID']='4242'
device._listener_pids=lambda port,deadline=None:set(owners.get(port,()))
def fake_run2(cmd,**k):
 ran.append(cmd);r=R()
 if cmd[0]=='ps':r.stdout={me:'emulator -avd x -port 5630 -read-only',4242:'/sdk/platform-tools/adb -L tcp:5639 fork-server server --reply-fd 4',5555:'adb -L tcp:5639 fork-server server'}[int(cmd[2])]
 if 'connect' in cmd and owners.get('flip_after_connect'):owners[5631]={999}
 return r
device.subprocess=types.SimpleNamespace(**{**vars(subprocess),'run':fake_run2,'check_output':lambda cmd,**k:ran.append(cmd) or ''})
device.adb('shell','settings','put','global','x','1')
assert any(c[0]==device.ADB and 'shell' in c for c in ran),'verified endpoint runs the command'
# 1) owners change between two calls: the second call (settings after pm clear) never reaches adb
ran.clear();owners[5631]={999}
try:device.adb('shell','settings','put','global','x','2');raise SystemExit('ownership cached across calls')
except PermissionError:pass
assert not any(c[0]==device.ADB for c in ran),'no adb after the transport changed owners'
# 2) owners change right after the reconnect: connect may run, the command must not
owners[5631]={me};owners['flip_after_connect']=1;ran.clear()
try:device.adb('shell','pm','clear',device.APP_ID);raise SystemExit('command ran after owner change')
except PermissionError:pass
assert [c for c in ran if c[0]==device.ADB and 'connect' not in c and 'start-server' not in c]==[],'only the reconnect, never the command: %s'%ran
# 3) the private adb port held by a non-adb process (or the emulator itself) is refused
owners.pop('flip_after_connect');owners[5631]={me};owners[5639]={me}
try:device.verify_endpoint(pid=me);raise SystemExit('adb port owned by the emulator accepted')
except PermissionError:pass
owners[5639]={4242};device._command=lambda pid,deadline=None:'/usr/bin/python3 server.py' if pid==4242 else 'emulator -port 5630'
try:device.verify_endpoint(pid=me);raise SystemExit('non-adb listener on the adb port accepted')
except PermissionError:pass
# 4) an unrelated adb server (another run's, pid 5555) on the private port is refused before start-server, connect or pm clear
owners[5639]={5555};device._command=lambda pid,deadline=None:{me:'emulator -port 5630',4242:'adb -L tcp:5639 fork-server server',5555:'adb -L tcp:5639 fork-server server'}[pid]
try:device.verify_endpoint(pid=me);raise SystemExit('unrelated adb listener accepted')
except PermissionError:pass
ran.clear()
try:device.adb('shell','pm','clear',device.APP_ID);raise SystemExit('adb ran against an unrelated adb server')
except PermissionError:pass
assert ran==[] or all(c[0]=='lsof' or c[0]=='ps' for c in ran),'no start-server/connect/pm clear: %s'%ran
# 5) the recorded adb plus a second listener, or nobody listening, is refused too
for held in ({4242,5555},set()):
 owners[5639]=held
 try:device.verify_endpoint(pid=me);raise SystemExit('adb port holders %s accepted'%sorted(held))
 except PermissionError:pass
# 6) the recorded adb server vanishes or is replaced during an isolated reconnect: start-server is never invoked, so adb cannot spawn an unrecorded
# daemon; the next ownership check fails and neither the command nor a second connect runs
for after in ({5555},set()):
 owners[5639]={4242};ran.clear()
 def fake_run3(cmd,after=after,**k):
  ran.append(cmd);r=R()
  if cmd[0]=='ps':r.stdout=device._command(int(cmd[2]))
  if 'connect' in cmd:owners[5639]=set(after)
  return r
 device.subprocess=types.SimpleNamespace(**{**vars(subprocess),'run':fake_run3,'check_output':lambda cmd,**k:ran.append(cmd) or ''})
 try:device.adb('shell','settings','put','global','x','3');raise SystemExit('command ran after the adb server was replaced')
 except PermissionError:pass
 assert not any('start-server' in c for c in ran),'isolated reconnect must never start a server: %s'%ran
 assert [c for c in ran if c[0]==device.ADB and 'connect' not in c]==[],'no command after the recorded server disappeared: %s'%ran
 assert len([c for c in ran if 'connect' in c])==1,'no retry connect against the replacement server: %s'%ran
device.subprocess=subprocess
# 7) the recorded pid is not an adb server on this port
owners[5639]={4242};device._command=lambda pid,deadline=None:'/usr/bin/python3 -L tcp:5639' if pid==4242 else 'emulator -port 5630'
try:device.verify_endpoint(pid=me);raise SystemExit('non-adb recorded pid accepted')
except PermissionError:pass
device.OUT=Path(tempfile.mkdtemp())
# deadline: ownership probes (lsof/ps) are capped to the remaining monotonic budget and expiry mid-verification raises in isolated mode
import time
del device._listener_pids,device._command
importlib.reload(device)
device.OUT=Path(tempfile.mkdtemp());device.CUSTOM_ENDPOINT=True;device.ADB_PORT,device.CONSOLE_PORT,device.TRANSPORT_PORT,device.METRO_PORT=5639,5630,5631,8629
clk=[100.0];timeouts=[]
os.environ['WHUMPO_ADB_PID']='4242'
device.time=types.SimpleNamespace(sleep=lambda s:None,monotonic=lambda:clk[0])
def slow_run(cmd,**k):
 timeouts.append(k.get('timeout'));clk[0]+=.4;r=R();r.stdout=str(me) if cmd[0]=='lsof' else 'emulator -avd x -port 5630 -read-only';return r
device.subprocess=types.SimpleNamespace(**{**vars(subprocess),'run':slow_run})
try:device.verify_endpoint(pid=me,deadline=clk[0]+1.0);raise SystemExit('verification outlived its deadline')
except TimeoutError:pass
assert all(t is not None and t<=1.0 for t in timeouts) and len(timeouts)<=3,'every probe capped to the remaining budget: %s'%timeouts
clk[0]=100.0;ran=[]
device.subprocess=types.SimpleNamespace(**{**vars(subprocess),'run':lambda cmd,**k:(ran.append(cmd),slow_run(cmd,**k))[-1],'check_output':lambda cmd,**k:ran.append(cmd) or ''})
os.environ['WHUMPO_EMULATOR_PID']=str(me)
try:device.adb('shell','pm','clear',device.APP_ID,attempts=1,deadline=clk[0]+1.0);raise SystemExit('adb ran past deadline')
except TimeoutError:pass
assert not [c for c in ran if c[0]==device.ADB],'no adb command after the deadline expired during ownership verification'
device.time=time
# one pinned command builder: loopback host and private port on every command; inherited server routing is neutralized
assert device.adb_argv('shell','id')[1:7]==['-H','127.0.0.1','-P','5639','-s',device.SERIAL]
assert device.adb_argv('kill-server',serial=False)[1:5]==['-H','127.0.0.1','-P','5639'] and '-s' not in device.adb_argv('kill-server',serial=False)
os.environ['ANDROID_ADB_SERVER_ADDRESS']='203.0.113.9';os.environ['ADB_SERVER_SOCKET']='tcp:203.0.113.9:1'
env=device.adb_env();assert 'ANDROID_ADB_SERVER_ADDRESS' not in env and 'ADB_SERVER_SOCKET' not in env and env['ANDROID_ADB_SERVER_PORT']=='5639'
del os.environ['ANDROID_ADB_SERVER_ADDRESS'],os.environ['ADB_SERVER_SOCKET']
seen=[];real_verify=device.verify_endpoint;device.verify_endpoint=lambda *a,**k:None
device.subprocess=types.SimpleNamespace(**{**vars(subprocess),'run':lambda cmd,**k:seen.append((cmd,k.get('env'))) or R(),'check_output':lambda cmd,**k:seen.append((cmd,k.get('env'))) or ''})
device.adb('shell','id')
assert len(seen)==2 and not any('start-server' in c for c,e in seen) and all(c[1:5]==['-H','127.0.0.1','-P','5639'] for c,e in seen) and all(e is not None and 'ANDROID_ADB_SERVER_ADDRESS' not in e for c,e in seen),seen
# legacy defaults still start the private daemon explicitly before reconnecting (recovery after the daemon stopped)
device.CUSTOM_ENDPOINT=False;device.ADB_PORT=5619;device.SERIAL='localhost:5621';seen.clear()
device.reconnect()
assert [c[1:] for c,e in seen]==[['-P','5619','start-server'],['-H','127.0.0.1','-P','5619','connect','localhost:5621']],seen
device.CUSTOM_ENDPOINT=True;device.ADB_PORT=5639;device.SERIAL='localhost:5631'
device.verify_endpoint=real_verify
# shot(): an invalid endpoint is refused before any screenshot helper starts
device.CONSOLE_PORT=5600;launched=[]
device.subprocess=types.SimpleNamespace(**{**vars(subprocess),'run':lambda cmd,**k:launched.append(cmd) or R(),'check_output':lambda cmd,**k:launched.append(cmd) or ''})
try:device.shot(str(Path(tempfile.mkdtemp())/'x.png'));raise SystemExit('shot reached a reserved console port')
except PermissionError:pass
assert launched==[],'no helper launched for an invalid endpoint: %s'%launched
os.environ.pop('WHUMPO_EMULATOR_PID',None);device.subprocess=subprocess
importlib.reload(device)
# cleanup_native is legacy-only: an isolated endpoint exits before any side effect
here=Path(__file__).resolve().parent
code='import sys,subprocess;sys.path.insert(0,%r);subprocess.run=lambda *a,**k:(_ for _ in ()).throw(AssertionError("subprocess"));exec(compile(open(%r).read(),"cleanup","exec"),{"__file__":%r})'%(str(here),str(here/'cleanup_native.py'),str(here/'cleanup_native.py'))
r=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,env={**{k:v for k,v in os.environ.items() if not k.startswith('WHUMPO_')},'WHUMPO_ADB_PORT':'5639','WHUMPO_EMULATOR_CONSOLE_PORT':'5630','WHUMPO_EMULATOR_TRANSPORT_PORT':'5631','WHUMPO_METRO_PORT':'8629','WHUMPO_EMULATOR_PID':str(me),'WHUMPO_EVIDENCE_ROOT':tempfile.mkdtemp()})
assert r.returncode!=0 and 'legacy-only' in r.stderr and 'AssertionError' not in r.stderr,r.stderr
# legacy console helper and cleanup use the same validated endpoint
import emulator_console
importlib.reload(emulator_console)
device.CUSTOM_ENDPOINT=True;device.CONSOLE_PORT,device.TRANSPORT_PORT,device.ADB_PORT=5600,5621,5619
socks=[]
real_cc=socket.create_connection;socket.create_connection=lambda *a,**k:socks.append(a) or (_ for _ in ()).throw(AssertionError('socket reached'))
try:emulator_console.console('kill');raise SystemExit('console reached a reserved port')
except PermissionError:pass
socket.create_connection=real_cc
assert socks==[]
# isolated runs need their own evidence sandbox; a rejected invocation leaves prior evidence intact (flow report, artifacts)
iso={**{k:v for k,v in os.environ.items() if not k.startswith('WHUMPO_')},'WHUMPO_ADB_PORT':'5639','WHUMPO_EMULATOR_CONSOLE_PORT':'5630','WHUMPO_EMULATOR_TRANSPORT_PORT':'5631','WHUMPO_METRO_PORT':'8629'}
sandbox=Path(tempfile.mkdtemp());(sandbox/'artifacts').mkdir();prior=sandbox/'artifacts/flow-verification.json';prior.write_text('{"passed": true}')
legacy=here.parent/'artifacts/flow-verification.json';legacy_before=legacy.read_bytes() if legacy.exists() else None
def flow(extra,script='verify_flow.py'):return subprocess.run([sys.executable,str(here/script)],capture_output=True,text=True,env={**iso,**extra},cwd=tempfile.mkdtemp(),timeout=120)
for extra,why in (({},'no evidence root'),({'WHUMPO_EVIDENCE_ROOT':str(here.parent)},'checkout as evidence root'),({'WHUMPO_EVIDENCE_ROOT':str(here.parent/'artifacts')},'directory inside the checkout'),({'WHUMPO_EVIDENCE_ROOT':str(sandbox/'missing')},'missing sandbox')):
 r=flow(extra);assert r.returncode!=0 and 'WHUMPO_EVIDENCE_ROOT' in r.stderr,(why,r.stderr[-400:])
 assert not (sandbox/'missing').exists(),'a rejected sandbox is never created'
# valid sandbox but no ownership proof (no emulator pid): rejected before the prior report is deleted
r=flow({'WHUMPO_EVIDENCE_ROOT':str(sandbox)});assert r.returncode!=0 and 'WHUMPO_EMULATOR_PID' in r.stderr and 'PermissionError' in r.stderr,r.stderr[-400:]
assert prior.read_text()=='{"passed": true}','rejected isolated flow must leave the prior report intact'
r=flow({'WHUMPO_EVIDENCE_ROOT':str(sandbox)},'verify_keyboard_android.py');assert r.returncode!=0 and prior.exists()
assert (legacy.read_bytes() if legacy.exists() else None)==legacy_before,'the checkout evidence was touched by a rejected isolated run'
# continuation: a rejected isolated invocation (no ownership proof) preserves the sandbox's prior continuation report
cprior=sandbox/'artifacts/v11-flow-continuation.json';cprior.write_text('{"passed": true, "prior": 1}')
r=flow({'WHUMPO_EVIDENCE_ROOT':str(sandbox)},'verify_flow_continuation.py');assert r.returncode!=0 and 'WHUMPO_EMULATOR_PID' in r.stderr,r.stderr[-400:]
assert cprior.read_text()=='{"passed": true, "prior": 1}','rejected continuation must not delete the prior report'
# evidence confinement: a sandbox symlink (artifacts, screenshots or a file) may not lead outside; an external file survives
outside=Path(tempfile.mkdtemp());ext=outside/'flow-verification.json';ext.write_text('external');box=Path(tempfile.mkdtemp()).resolve()
(box/'artifacts').symlink_to(outside);(box/'screenshots').symlink_to(outside)
real_out,real_custom=device.OUT,device.CUSTOM_ENDPOINT;device.OUT=box;device.CUSTOM_ENDPOINT=True
for bad in ('artifacts','artifacts/flow-verification.json','screenshots/android/x.png',str(outside/'x.png'),'../escape.png'):
 try:device.confine(bad);raise SystemExit('escaping evidence path accepted: %s'%bad)
 except PermissionError:pass
try:device.artifacts_dir();raise SystemExit('artifacts symlink accepted')
except PermissionError:pass
try:device.shot('screenshots/android/x.png');raise SystemExit('screenshot through a symlink accepted')
except PermissionError:pass
assert ext.read_text()=='external' and sorted(p.name for p in outside.iterdir())==['flow-verification.json'],'external evidence was touched'
(box/'artifacts').unlink();(box/'screenshots').unlink();assert device.artifacts_dir()==box/'artifacts' and device.confine('screenshots/android/a.png').parent.name=='android'
device.OUT,device.CUSTOM_ENDPOINT=real_out,real_custom
# checkout-writing capture scripts refuse isolated mode before any side effect
for cap in ('capture_android.py','capture_android_fast.py','capture_polish_android.py'):
 r=flow({'WHUMPO_EVIDENCE_ROOT':str(sandbox)},cap);assert r.returncode!=0 and 'refusing isolated mode' in r.stderr,(cap,r.stderr[-300:])
# keyboard evidence: the artifacts directory is created in a fresh sandbox before the report is written
src=(here/'verify_keyboard_android.py').read_text()
assert src.index("artifacts_dir()")<src.index("adb('shell','settings','put','system','font_scale','1.0');launch") and "(artifacts_dir()/'v11-keyboard-android.json')" in src
print('device guard checks passed')
