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
def settle(focus_seq):
 taps=[];clock=[0.0];seq=iter(focus_seq)
 tree=ET.fromstring('<hierarchy><node package="android" resource-id="android:id/alertTitle" text="System UI isn\'t responding" bounds="[0,0][9,9]"/><node package="android" resource-id="android:id/aerr_wait" bounds="[10,10][30,30]"/></hierarchy>')
 device.time=types.SimpleNamespace(sleep=lambda s:clock.__setitem__(0,clock[0]+s),time=lambda:clock[0],monotonic=lambda:clock[0],time_ns=lambda:0)
 device.focus_line=lambda d=None:next(seq,DIALOG)
 device.fresh_tree=lambda p,d=None:tree
 device.guarded_tap=lambda x,y,f,d=None:taps.append((x,y,f)) or True
 device.adb=lambda *a,**k:''
 device.ROOT=Path(tempfile.mkdtemp())
 try:device.settle_system_ui(timeout=30);err=None
 except AssertionError as e:err=str(e)
 return taps,err
taps,err=settle([DIALOG]*40);assert len(taps)==1 and err and 'did not clear' in err,'one injection only for a persisting window'
taps,err=settle([DIALOG,DIALOG,APP]);assert len(taps)==1 and err is None
DIALOG_B='  mCurrentFocus=Window{4d5e6f u0 Application Not Responding: com.android.systemui}'
taps,err=settle([DIALOG,DIALOG_B,DIALOG,DIALOG]);assert [t[2] for t in taps]==[DIALOG,DIALOG_B],'A->B->A must not re-tap A: '+str(taps)
taps,err=settle([DIALOG,DIALOG_B,DIALOG,DIALOG_B,DIALOG]*10);assert len(taps)==2 and err and 'did not clear' in err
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
vc.root=d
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
d=fresh(src.replace(vc.RESUME_AT,''));vc.root=d
try:vc.main();raise SystemExit('main accepted a broken split')
except vc.SplitError:pass
assert not (d/'artifacts/v11-flow-continuation.json').exists() and json.loads((d/'artifacts/flow-verification.json').read_text())['full']==1
d=fresh(src);vc.root=d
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
device.fresh_tree=late_anr;device.guarded_tap=lambda *a,**k:taps.append(a) or True;device.ROOT=Path(tempfile.mkdtemp())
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
import tempfile,pathlib;device.ROOT=pathlib.Path(tempfile.mkdtemp())
try:device.settle_system_ui(timeout=5)
except Exception:pass
print(len(taps))
"""%(str(Path(__file__).resolve().parent),DIALOG)
for flags in ([],['-O']):
 r=subprocess.run([sys.executable,*flags,'-c',code],capture_output=True,text=True);assert r.stdout.strip()=='0','taps sent with flags %s: %s%s'%(flags,r.stdout,r.stderr)
print('device guard checks passed')
