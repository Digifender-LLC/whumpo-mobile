import os,subprocess,time,re,shlex,urllib.parse,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.environ['ANDROID_ADB_SERVER_PORT']='5619'
ADB=str(Path.home()/'Library/Android/sdk/platform-tools/adb')
def _text(v):
 return v.decode(errors='replace') if isinstance(v,bytes) else (v or '')
def _budget(deadline,cap):
 """Seconds a subprocess may still run: capped, and never beyond a monotonic deadline (None = no deadline)."""
 if deadline is None:return cap
 left=deadline-time.monotonic()
 if left<=0:raise TimeoutError('deadline exceeded before the device call')
 return min(cap,left)
def _pause(seconds,deadline):
 """Retry delay capped to the remaining monotonic budget; raises instead of sleeping past an expired deadline."""
 time.sleep(_budget(deadline,seconds))
def adb(*args,attempts=4,deadline=None):
 for attempt in range(attempts):
  try:
   subprocess.run([ADB,'-P','5619','connect','localhost:5621'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=_budget(deadline,10))
   return subprocess.check_output([ADB,'-P','5619','-s','localhost:5621',*args],text=True,stderr=subprocess.STDOUT,timeout=_budget(deadline,30))
  except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:
   out=_text(getattr(e,'output',None))
   if IDLE_ERROR in out.lower():raise _idle_failure(out)
   if attempt==attempts-1 or (deadline is not None and time.monotonic()>=deadline):raise
   _pause(.5,deadline)
def tap(x,y,attempts=4,deadline=None):
 """With a deadline, adb() re-checks the remaining budget after the reconnect and before sending input, so no tap is sent late."""
 adb('shell','input','tap',str(x),str(y),attempts=attempts,deadline=deadline);time.sleep(.5)
IDLE_ERROR='could not get idle state'
class UiAutomatorIdleError(RuntimeError):
 """UIAutomator could not reach an idle state; never retried or masked so the cause can be investigated."""
def _idle_failure(raw):
 try:
  (ROOT/'artifacts').mkdir(exist_ok=True)
  (ROOT/'artifacts'/'v11-uiautomator-idle-failure.txt').write_text(raw)
 except OSError:pass # diagnostics are best-effort; the typed idle error must still propagate
 return UiAutomatorIdleError(IDLE_ERROR+' (raw output in artifacts/v11-uiautomator-idle-failure.txt): '+raw.strip())
def fresh_tree(remote,deadline=None):
 """Dump the UI hierarchy to a cleared remote path and return its root. The dump must report success; an idle-state
 failure or a missing/unparseable file propagates before any XML is read, so an old tree can never be used."""
 adb('shell','rm','-f',remote,deadline=deadline)
 result=adb('shell','uiautomator','dump',remote,deadline=deadline)
 if IDLE_ERROR in result.lower():raise _idle_failure(result)
 if 'dumped to:' not in result:raise RuntimeError('UIAutomator did not write a fresh tree: '+result)
 return ET.fromstring(adb('shell','cat',remote,deadline=deadline))
def nodes(deadline=None):
 """Fresh hierarchy nodes. With a monotonic deadline, every device call and retry is bounded by the time left and a tree
 that arrives after the deadline is rejected rather than returned."""
 for attempt in range(4):
  try:
   ns=list(fresh_tree('/sdcard/whumpo-expo-v11.xml',deadline).iter('node'))
   if deadline is not None and time.monotonic()>deadline:raise TimeoutError('hierarchy arrived after the deadline; discarded')
   return ns
  except UiAutomatorIdleError:raise
  except (subprocess.CalledProcessError,RuntimeError,ET.ParseError) as e:
   out=_text(getattr(e,'output',None))
   if IDLE_ERROR in out.lower():raise _idle_failure(out)
   if attempt==3 or (deadline is not None and time.monotonic()>=deadline):raise
   _pause(1,deadline)
def find(text,exact=False):
 for n in nodes():
  if any(v==text if exact else text in v for v in [n.get('text',''),n.get('content-desc','')]):return n
 return None
def click(text,exact=False,timeout=30):
 # Wait for the target to be present in a fresh tree (screen transitions are asynchronous); still fails on timeout.
 # Monotonic deadline: a tree returned after it is discarded and no input is sent.
 deadline=time.monotonic()+timeout
 while True:
  matches=[n for n in nodes(deadline) if any(v==text if exact else text in v for v in [n.get('text',''),n.get('content-desc','')])]
  if matches or time.monotonic()>=deadline:break
 matches.sort(key=lambda n:n.get('clickable')!='true')
 n=matches[0] if matches else None;assert n is not None,'Missing '+text
 x1,y1,x2,y2=map(int,re.findall(r'\d+',n.get('bounds')));tap((x1+x2)//2,(y1+y2)//2,deadline=deadline)
GUARD_MISMATCH=87
DUMP_TIMEOUT_MARKER='DUMP TIMEOUT' # AOSP dumpsys prints "*** SERVICE 'window' DUMP TIMEOUT (...) EXPIRED ***" and may still exit 0 with a partial dump
GUARD_DUMP_FAILED=88 # dumpsys failed: nothing is matched or tapped and the error propagates
# Android reports mCurrentFocus once per display, and an unqualified `input tap` targets the default display (id 0). The
# focus record is therefore taken ONLY from the "Display: mDisplayId=0" section, identically on the host and on the device.
# No section, no focus record, or two different records in that section is ambiguous and never authorizes a tap.
# The section ends at the next Display header or the next top-level "WINDOW MANAGER ..." dump header (e.g. LAST ANR), so a
# later section's mCurrentFocus-like text can never be read as the default display's focus.
GUARD_AWK=r'''/^WINDOW MANAGER /{d=0;next}
/^[ \t]*Display: mDisplayId=/{d=($0 ~ /mDisplayId=0([^0-9]|$)/);next}
d && /mCurrentFocus=/{if(!($0 in seen)){seen[$0]=1;n++;line=$0}}
END{if(n!=1)exit 2;if(line!=ENVIRON["WM_EXPECTED_FOCUS"])exit 3}'''
def default_display_focus(dump):
 """Return the single distinct mCurrentFocus line of the default display in a `dumpsys window` dump; raise if absent or ambiguous.
 Mirrors GUARD_AWK, which runs on the device."""
 inside=False;found=[]
 for l in dump.splitlines():
  if l.startswith('WINDOW MANAGER '):inside=False;continue
  if re.match(r'[ \t]*Display: mDisplayId=',l):inside=bool(re.search(r'mDisplayId=0(?:[^0-9]|$)',l));continue
  if inside and 'mCurrentFocus=' in l and l not in found:found.append(l)
 if len(found)!=1:raise RuntimeError('Default-display focus is %s in the WindowManager dump; refusing to act'%('missing' if not found else 'ambiguous (%d distinct records)'%len(found)))
 return found[0]
def guarded_tap(x,y,expected_focus,deadline=None):
 """Tap only while the verified System UI dialog still holds focus on the default display. The focus comparison and the tap
 run inside ONE device-side shell command, so the host reconnect in adb() cannot open a gap between check and input. If
 focus differs (exit 87) nothing is sent and False is returned; a missing/ambiguous focus record or failed dump (exit 88)
 raises. Single attempt: an errored tap has an unknown outcome and is never replayed."""
 cmd='out=$(dumpsys window) || exit %d; case "$out" in *%s*) exit %d;; esac; printf "%%s\\n" "$out" | WM_EXPECTED_FOCUS=%s awk %s; rc=$?; [ $rc -eq 0 ] || { [ $rc -eq 3 ] && exit %d; exit %d; }; input tap %d %d'%(GUARD_DUMP_FAILED,shlex.quote(DUMP_TIMEOUT_MARKER),GUARD_DUMP_FAILED,shlex.quote(expected_focus.rstrip('\n')),shlex.quote(GUARD_AWK),GUARD_MISMATCH,GUARD_DUMP_FAILED,x,y)
 try:adb('shell',cmd,attempts=1,deadline=deadline)
 except subprocess.CalledProcessError as e:
  if e.returncode==GUARD_MISMATCH:return False
  raise
 return True # no fixed sleep: the caller rechecks focus immediately
SYSTEMUI_ANR_TEXT="System UI isn't responding"
SYSTEMUI_ANR_TITLE="Application Not Responding: com.android.systemui"
def focus_line(deadline=None):
 out=adb('shell','dumpsys','window',deadline=deadline)
 if DUMP_TIMEOUT_MARKER in out:raise RuntimeError('WindowManager dump timed out; focus is unverifiable')
 return default_display_focus(out)
def settle_system_ui(timeout=120):
 """Cold-boot emulators can show a modal 'System UI isn't responding' dialog that steals focus from the app
 (observed: focused 'Application Not Responding: com.android.systemui' dialog). Record the evidence, then press the dialog's own
 'Wait' button. Only the System UI dialog is handled: an ANR of the Whumpo app, an unverifiable dialog, a failed dump
 or a focus change between the dump and the tap is never tapped and fails the run."""
 deadline=time.monotonic()+timeout # one monotonic deadline bounds focus lookup, log collection, hierarchy capture and the guarded tap
 tapped=set() # focus lines of dialogs already sent one successful Wait tap: a window is never tapped twice, even after focus moves A->B->A
 while time.monotonic()<deadline:
  line=focus_line(deadline)
  if 'Application Not Responding' not in line:return
  if line in tapped:time.sleep(max(0,min(1,deadline-time.monotonic())));continue # poll only; fails at the deadline if the same window persists
  if not re.search(r'Window\{\S+ \S+ '+re.escape(SYSTEMUI_ANR_TITLE)+r'\}',line):raise AssertionError('Unexpected ANR dialog: '+line.strip())
  (ROOT/'artifacts').mkdir(exist_ok=True)
  (ROOT/'artifacts'/'v11-systemui-anr.txt').write_text(line+'\n'+adb('shell','logcat','-d','-b','events','-t','400',deadline=deadline))
  tree=fresh_tree('/sdcard/whumpo-anr-%d-%d.xml'%(os.getpid(),time.time_ns()),deadline)
  ns=list(tree.iter('node'))
  if time.monotonic()>=deadline:raise TimeoutError('ANR hierarchy arrived after the deadline; refusing to tap')
  if any(n.get('package')==APP_ID for n in ns):raise AssertionError('ANR tree belongs to the Whumpo app; refusing to tap')
  titles=[n for n in ns if n.get('resource-id')=='android:id/alertTitle' and n.get('package')=='android']
  waits=[n for n in ns if n.get('resource-id')=='android:id/aerr_wait' and n.get('package')=='android']
  if len(titles)!=1 or titles[0].get('text','').replace('\u2019',"'")!=SYSTEMUI_ANR_TEXT:raise AssertionError('ANR tree is not exactly one System UI dialog; refusing to tap')
  if len(waits)!=1:raise AssertionError('System UI ANR dialog has no single Wait button; refusing to tap')
  wait=waits[0]
  x1,y1,x2,y2=map(int,re.findall(r'\d+',wait.get('bounds')))
  if not guarded_tap((x1+x2)//2,(y1+y2)//2,line,deadline):continue # focus changed since the dump: nothing was sent; discard the XML and re-evaluate from a fresh dump
  tapped.add(line) # recheck focus immediately; polling above is bounded by the deadline
 raise AssertionError('System UI ANR dialog did not clear')
APP_ID='com.whumpo.expomock'
def launch(path='today',restart=False):
 settle_system_ui()
 if restart:adb('shell','am','force-stop',APP_ID)
 adb('shell','am','start','-n',APP_ID+'/.MainActivity');time.sleep(.5)
 adb('shell','am','start','-a','android.intent.action.VIEW','-d','exp+whumpo-expo-mock://?__expo_url=http%3A%2F%2F10.0.2.2%3A8619',APP_ID);time.sleep(1)
 for attempt in range(30):
  ns=nodes()
  dismiss=next((n for n in ns if n.get('text')=='Got it'),None)
  if dismiss is not None:
   x1,y1,x2,y2=map(int,re.findall(r'\d+',dismiss.get('bounds')));tap((x1+x2)//2,(y1+y2)//2);continue
  if any(n.get('text')=='Development Build' for n in ns):
   recent=next((n for n in ns if n.get('text')=='http://10.0.2.2:8619'),None)
   if recent is not None:
    x1,y1,x2,y2=map(int,re.findall(r'\d+',recent.get('bounds')));tap((x1+x2)//2,(y1+y2)//2)
   else:adb('shell','am','start','-a','android.intent.action.VIEW','-d','exp+whumpo-expo-mock://?__expo_url=http%3A%2F%2F10.0.2.2%3A8619',APP_ID)
   time.sleep(2);continue
  if any(n.get('content-desc')=='Open Partner history' for n in ns):break
  time.sleep(1)
 else:raise AssertionError('Native Whumpo app did not become ready')
 click('Today',True)
 if path!='today':click({'more':'More','partner':'Partner','settings':'More'}[path],True)
 if path=='settings':click('Open settings',True)
 assert re.search(r'(?:topResumedActivity|ResumedActivity)[^\n]*com\.whumpo\.expomock',adb('shell','dumpsys','activity','activities')), 'Native app must be foreground'

def swipe():adb('shell','input','swipe','520','1740','520','650','400');time.sleep(.4)
def back():adb('shell','input','keyevent','4');time.sleep(.4)
def shot(path):
 time.sleep(.9) # Record a settled state after Android ripple/keyboard transitions.
 from PIL import Image
 out=ROOT/'screenshots/temp';out.mkdir(parents=True,exist_ok=True);Path(path).parent.mkdir(parents=True,exist_ok=True)
 p=subprocess.check_output([str(ROOT/'.venv/bin/python'),str(ROOT/'scripts/emu_shot.py'),'5620',str(out)],text=True).strip();im=Image.open(p)
 if im.size==(1080,2400):im=im.crop((0,30,1080,2370))
 assert im.size==(1080,2340),im.size
 im.save(path);Path(p).unlink()
 print('Captured '+str(path),flush=True)
 if Path(path).name in ['02-more.png','07-more-200pct.png']:
  assert sum(n for n,c in im.convert('RGB').getcolors(im.width*im.height) if c==(48,48,48))>200000, 'More capture must contain the native tile grid'
