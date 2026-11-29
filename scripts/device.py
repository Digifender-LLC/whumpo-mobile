import os,subprocess,time,re,shlex,urllib.parse,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.environ['ANDROID_ADB_SERVER_PORT']='5619'
ADB=str(Path.home()/'Library/Android/sdk/platform-tools/adb')
def _text(v):
 return v.decode(errors='replace') if isinstance(v,bytes) else (v or '')
def adb(*args):
 for attempt in range(4):
  try:
   subprocess.run([ADB,'-P','5619','connect','localhost:5621'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
   return subprocess.check_output([ADB,'-P','5619','-s','localhost:5621',*args],text=True,stderr=subprocess.STDOUT,timeout=30)
  except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:
   out=_text(getattr(e,'output',None))
   if IDLE_ERROR in out.lower():raise _idle_failure(out)
   if attempt==3:raise
   time.sleep(.5)
def tap(x,y):adb('shell','input','tap',str(x),str(y));time.sleep(.5)
IDLE_ERROR='could not get idle state'
class UiAutomatorIdleError(RuntimeError):
 """UIAutomator could not reach an idle state; never retried or masked so the cause can be investigated."""
def _idle_failure(raw):
 Path(ROOT/'artifacts').mkdir(exist_ok=True)
 (ROOT/'artifacts'/'v11-uiautomator-idle-failure.txt').write_text(raw)
 return UiAutomatorIdleError(IDLE_ERROR+' (raw output in artifacts/v11-uiautomator-idle-failure.txt): '+raw.strip())
def fresh_tree(remote):
 """Dump the UI hierarchy to a cleared remote path and return its root. The dump must report success; an idle-state
 failure or a missing/unparseable file propagates before any XML is read, so an old tree can never be used."""
 adb('shell','rm','-f',remote)
 result=adb('shell','uiautomator','dump',remote)
 if IDLE_ERROR in result.lower():raise _idle_failure(result)
 if 'dumped to:' not in result:raise RuntimeError('UIAutomator did not write a fresh tree: '+result)
 return ET.fromstring(adb('shell','cat',remote))
def nodes():
 for attempt in range(4):
  try:return list(fresh_tree('/sdcard/whumpo-expo-v11.xml').iter('node'))
  except UiAutomatorIdleError:raise
  except (subprocess.CalledProcessError,RuntimeError,ET.ParseError) as e:
   out=_text(getattr(e,'output',None))
   if IDLE_ERROR in out.lower():raise _idle_failure(out)
   if attempt==3:raise
   time.sleep(1)
def find(text,exact=False):
 for n in nodes():
  if any(v==text if exact else text in v for v in [n.get('text',''),n.get('content-desc','')]):return n
 return None
def click(text,exact=False,timeout=30):
 # Wait for the target to be present in a fresh tree (screen transitions are asynchronous); still fails on timeout.
 deadline=time.time()+timeout
 while True:
  matches=[n for n in nodes() if any(v==text if exact else text in v for v in [n.get('text',''),n.get('content-desc','')])]
  if matches or time.time()>=deadline:break
 matches.sort(key=lambda n:n.get('clickable')!='true')
 n=matches[0] if matches else None;assert n is not None,'Missing '+text
 x1,y1,x2,y2=map(int,re.findall(r'\d+',n.get('bounds')));tap((x1+x2)//2,(y1+y2)//2)
SYSTEMUI_ANR_TITLE="Application Not Responding: com.android.systemui"
def focus_line():
 return next((l for l in adb('shell','dumpsys','window').splitlines() if 'mCurrentFocus' in l),'')
def settle_system_ui(timeout=120):
 """Cold-boot emulators can show a modal 'System UI isn't responding' dialog that steals focus from the app
 (observed: focused 'Application Not Responding: com.android.systemui' dialog). Record the evidence, then press the dialog's own
 'Wait' button. Only the System UI dialog is handled: an ANR of the Whumpo app, an unverifiable dialog, a failed dump
 or a focus change between the dump and the tap is never tapped and fails the run."""
 deadline=time.time()+timeout
 while time.time()<deadline:
  line=focus_line()
  if 'Application Not Responding' not in line:return
  if SYSTEMUI_ANR_TITLE not in line:raise AssertionError('Unexpected ANR dialog: '+line.strip())
  (ROOT/'artifacts').mkdir(exist_ok=True)
  (ROOT/'artifacts'/'v11-systemui-anr.txt').write_text(line+'\n'+adb('shell','logcat','-d','-b','events','-t','400'))
  tree=fresh_tree('/sdcard/whumpo-anr-%d-%d.xml'%(os.getpid(),time.time_ns()))
  ns=list(tree.iter('node'))
  if any(n.get('package')==APP_ID for n in ns):raise AssertionError('ANR tree belongs to the Whumpo app; refusing to tap')
  wait=next((n for n in ns if n.get('resource-id')=='android:id/aerr_wait'),None)
  assert wait is not None,'System UI ANR dialog has no Wait button'
  assert any('System UI' in n.get('text','') for n in ns),'ANR tree is not the System UI dialog; refusing to tap'
  now=focus_line()
  if SYSTEMUI_ANR_TITLE not in now:
   if 'Application Not Responding' in now:raise AssertionError('Unexpected ANR dialog: '+now.strip())
   continue # dialog cleared by itself between dump and tap; re-evaluate from a fresh focus read
  x1,y1,x2,y2=map(int,re.findall(r'\d+',wait.get('bounds')));tap((x1+x2)//2,(y1+y2)//2)
  time.sleep(2)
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
