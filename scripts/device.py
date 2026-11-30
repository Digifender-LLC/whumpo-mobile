import os,subprocess,sys,time,re,shlex,secrets,tempfile,urllib.parse,xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
# Endpoints. Defaults are the project's private ports; WHUMPO_* variables select another private endpoint (e.g. a second disposable
# emulator). Any non-default adb/console/transport/Metro port is treated as an isolated run and requires WHUMPO_EMULATOR_PID and WHUMPO_ADB_PID (see
# verify_endpoint), so app data and settings are never changed on a device this run did not start.
DEFAULT_PORTS={'WHUMPO_ADB_PORT':5619,'WHUMPO_EMULATOR_CONSOLE_PORT':5620,'WHUMPO_EMULATOR_TRANSPORT_PORT':5621,'WHUMPO_METRO_PORT':8619}
def _port(name):
 raw=os.environ.get(name)
 if raw is None:return DEFAULT_PORTS[name]
 if not raw.isdigit() or not 1024<=int(raw)<=65535:raise ValueError('%s must be a port number, got %r'%(name,raw))
 return int(raw)
ADB_PORT=_port('WHUMPO_ADB_PORT');CONSOLE_PORT=_port('WHUMPO_EMULATOR_CONSOLE_PORT');TRANSPORT_PORT=_port('WHUMPO_EMULATOR_TRANSPORT_PORT');METRO_PORT=_port('WHUMPO_METRO_PORT')
SERIAL='localhost:%d'%TRANSPORT_PORT
RESERVED_PORTS=frozenset({5037,5586,5587,5600,5601,5602,5603,*DEFAULT_PORTS.values()}) # shared/existing endpoints an isolated run may never use
CUSTOM_ENDPOINT=(ADB_PORT,CONSOLE_PORT,TRANSPORT_PORT,METRO_PORT)!=tuple(DEFAULT_PORTS.values())
# Evidence sandbox: screenshots/ and artifacts/ are written here (default: the checkout) so existing evidence stays intact.
OUT=Path(os.environ.get('WHUMPO_EVIDENCE_ROOT') or ROOT).resolve()
def verify_evidence_root():
 """An isolated run must write evidence to its own existing sandbox directory outside the checkout, never fall back to the checkout's
 screenshots/artifacts (legacy default is unchanged). Checked before anything is created, deleted or overwritten."""
 if not CUSTOM_ENDPOINT:return
 if OUT==ROOT or ROOT in OUT.parents or OUT in ROOT.parents or not OUT.is_dir():raise PermissionError('Isolated run requires WHUMPO_EVIDENCE_ROOT, an existing directory outside the checkout (got %s); refusing to touch evidence'%OUT)
verify_evidence_root()
def confine(path):
 """Resolve a path inside the evidence root, independently of the caller's working directory."""
 p=Path(path);p=(p if p.is_absolute() else OUT/p).resolve()
 if p!=OUT and OUT not in p.parents:raise PermissionError('Evidence path %s resolves outside the sandbox %s; refusing to write'%(p,OUT))
 return p
def refuse_isolated(name):
 """Scripts that write to the checkout (screenshots, compare/) must not run against an isolated endpoint; call before any side effect."""
 if CUSTOM_ENDPOINT:raise PermissionError('%s writes to the checkout and supports only the default endpoints; refusing isolated mode'%name)

@contextmanager
def _evidence_parent(path, *, create=False):
 """Open the checked directory and keep writes, replacement and cleanup relative to its descriptor."""
 target = confine(path)
 parts = target.relative_to(OUT).parts
 if not parts:
  raise PermissionError('Evidence output must name a file inside the evidence root')
 flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
 directory = os.open(OUT, flags)
 try:
  for part in parts[:-1]:
   if create:
    try:
     os.mkdir(part, mode=0o700, dir_fd=directory)
    except FileExistsError:
     pass
   child = os.open(part, flags, dir_fd=directory)
   os.close(directory)
   directory = child
  yield directory, parts[-1]
 finally:
  os.close(directory)

@contextmanager
def open_evidence(path):
 """Write a file privately, then publish it atomically beside its final name."""
 with _evidence_parent(path, create=True) as (directory, name):
  temporary = '.whumpo-' + secrets.token_hex(16) + '.tmp'
  descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                       0o600, dir_fd=directory)
  try:
   with os.fdopen(descriptor, 'wb') as output:
    yield output
   os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
  except BaseException:
   try:
    os.unlink(temporary, dir_fd=directory)
   except FileNotFoundError:
    pass
   raise

def write_evidence(path, text):
 with open_evidence(path) as output:
  output.write(text.encode('utf-8'))

def clear_evidence(path):
 """Invalidate a previous report without creating a directory to do so."""
 try:
  with _evidence_parent(path) as (directory, name):
   os.unlink(name, dir_fd=directory)
 except FileNotFoundError:
  pass

os.environ['ANDROID_ADB_SERVER_PORT']=str(ADB_PORT)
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
def _listener_pids(port,deadline=None):
 """PIDs listening on a local TCP port (lsof); empty when nothing listens. Capped to the remaining monotonic budget."""
 r=subprocess.run(['lsof','-nP','-iTCP:%d'%port,'-sTCP:LISTEN','-t'],capture_output=True,text=True,timeout=_budget(deadline,15))
 return {int(x) for x in r.stdout.split() if x.isdigit()}
def verify_endpoint(pid=None,deadline=None,adb_pid=None):
 """Raise unless the configured isolated endpoint belongs to the emulator process this run started (WHUMPO_EMULATOR_PID):
 that process must be the only listener on the console and transport ports, must have been started with exactly this console
 port, and the private adb port must be held by exactly the adb server recorded in WHUMPO_ADB_PID (nobody else, not even another adb). Default endpoints need no token (the project's own
 device); custom endpoints without a token are refused. Runs before the first device call and before any pm clear/settings.
 With a monotonic deadline every lsof/ps probe is capped to the time left and an expired budget raises TimeoutError."""
 if not CUSTOM_ENDPOINT:return
 verify_evidence_root()
 raw=os.environ.get('WHUMPO_EMULATOR_PID') if pid is None else str(pid)
 if not raw or not raw.isdigit():raise PermissionError('Custom adb/console/Metro endpoint requires WHUMPO_EMULATOR_PID of the emulator started for this run; refusing device access')
 pid=int(raw)
 ports={ADB_PORT,CONSOLE_PORT,TRANSPORT_PORT,METRO_PORT}
 if len(ports)!=4:raise PermissionError('Isolated endpoint ports collide; refusing device access')
 if ports&RESERVED_PORTS:raise PermissionError('Isolated endpoint uses reserved/shared port(s) %s; every adb, console, transport and Metro port must be private (all-default mode is the only way to use 5619/5620/5621/8619)'%sorted(ports&RESERVED_PORTS))
 for port in (CONSOLE_PORT,TRANSPORT_PORT):
  owners=_listener_pids(port,deadline)
  if owners!={pid}:raise PermissionError('Port %d is owned by %s, not the emulator started for this run (pid %d); refusing device access'%(port,sorted(owners) or 'nobody',pid))
 cmdline=_command(pid,deadline)
 if not re.search(r'(?:^|\s)-port\s+%d(?:\s|$)'%CONSOLE_PORT,cmdline):raise PermissionError('Process %d was not started with -port %d; refusing device access'%(pid,CONSOLE_PORT))
 # The private adb server must be exactly the process the run launcher recorded (WHUMPO_ADB_PID, started with -L tcp:<adb port>
 # before the run): another run's server, an unrelated listener or a missing/replaced server is refused before any adb command,
 # so start-server can never reuse or replace a server this run does not own.
 raw_adb=os.environ.get('WHUMPO_ADB_PID') if adb_pid is None else str(adb_pid)
 if not raw_adb or not raw_adb.isdigit():raise PermissionError('Custom adb/console/Metro endpoint requires WHUMPO_ADB_PID of the private adb server started for this run; refusing device access')
 adb_pid=int(raw_adb)
 if adb_pid==pid:raise PermissionError('WHUMPO_ADB_PID must not be the emulator process; refusing device access')
 owners=_listener_pids(ADB_PORT,deadline)
 if owners!={adb_pid}:raise PermissionError('Private adb port %d is owned by %s, not the adb server recorded for this run (pid %d); refusing device access'%(ADB_PORT,sorted(owners) or 'nobody',adb_pid))
 words=_command(adb_pid,deadline).split()
 if os.path.basename((words or [''])[0])!='adb' or not re.search(r'(?:^|\s)-L\s+tcp:%d(?:\s|$)'%ADB_PORT,' '.join(words)):raise PermissionError('Process %d is not an adb server listening on tcp:%d; refusing device access'%(adb_pid,ADB_PORT))
 return pid
def _command(pid,deadline=None):
 return subprocess.run(['ps','-p',str(pid),'-o','command='],capture_output=True,text=True,timeout=_budget(deadline,15)).stdout
def verify_adb_listener(deadline=None):
 """Every listener on the private adb port must be an adb server (used before stopping it, in any endpoint mode)."""
 for owner in _listener_pids(ADB_PORT,deadline):
  if os.path.basename((_command(owner,deadline).split() or [''])[0])!='adb':raise PermissionError('Port %d is held by pid %d, which is not an adb server; refusing to stop it'%(ADB_PORT,owner))
ADB_LOOPBACK='127.0.0.1'
def adb_argv(*args,serial=True):
 """The single adb command builder: pins the validated loopback host and private port on the command line, so an inherited
 ANDROID_ADB_SERVER_ADDRESS/ADB_SERVER_SOCKET can never route a command to a server the ownership check did not inspect."""
 return [ADB,'-H',ADB_LOOPBACK,'-P',str(ADB_PORT),*(['-s',SERIAL] if serial else []),*args]
def adb_env():
 env={k:v for k,v in os.environ.items() if k not in ('ANDROID_ADB_SERVER_ADDRESS','ADB_SERVER_SOCKET','ANDROID_ADB_SERVER_SOCKET')}
 env['ANDROID_ADB_SERVER_PORT']=str(ADB_PORT);return env
def reconnect(deadline=None):
 """Reconnect to the private transport. Legacy defaults explicitly start the private loopback daemon first (adb never auto-starts one when
 -H is pinned; no -H here, inherited address removed). An isolated run never starts a server: the launcher-owned adb recorded in
 WHUMPO_ADB_PID must already exist. Check ownership immediately before and after connect so callers can send a command only
 after the same isolated endpoint is verified again."""
 verify_endpoint(deadline=deadline)
 if not CUSTOM_ENDPOINT:subprocess.run([ADB,'-P',str(ADB_PORT),'start-server'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=_budget(deadline,15),env=adb_env())
 subprocess.run(adb_argv('connect',SERIAL,serial=False),check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=_budget(deadline,10),env=adb_env())
 verify_endpoint(deadline=deadline)
def adb(*args,attempts=4,deadline=None):
 for attempt in range(attempts):
  try:
   reconnect(deadline) # ends with an ownership check, immediately before the command
   return subprocess.check_output(adb_argv(*args),text=True,stderr=subprocess.STDOUT,timeout=_budget(deadline,30),env=adb_env())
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
 path='artifacts/v11-uiautomator-idle-failure.txt'
 try:
  write_evidence(path,raw)
 except (OSError, ValueError, RuntimeError) as error:
  return UiAutomatorIdleError(f'{IDLE_ERROR} (could not save diagnostic: {error}): {raw.strip()}')
 return UiAutomatorIdleError(f'{IDLE_ERROR} (raw output in {path}): {raw.strip()}')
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
def concrete_focus(line):
 """True only for a real focused window record ('mCurrentFocus=Window{... name}'); 'mCurrentFocus=null' and anything else is not."""
 return re.search(r'mCurrentFocus=Window\{\S+ \S+ \S+[^}]*\}',line) is not None
_TAPPED_ANR=set() # Window tokens persist across launches within this emulator run.
def settle_system_ui(timeout=120):
 """Cold-boot emulators can show a modal 'System UI isn't responding' dialog that steals focus from the app
 (observed: focused 'Application Not Responding: com.android.systemui' dialog). Record the evidence, then press the dialog's own
 'Wait' button. Only the System UI dialog is handled: an ANR of the Whumpo app, an unverifiable dialog, a failed dump
 or a focus change between the dump and the tap is never tapped and fails the run."""
 deadline=time.monotonic()+timeout # one monotonic deadline bounds focus lookup, log collection, hierarchy capture and the guarded tap
 tapped=_TAPPED_ANR # a window is never tapped twice, even after focus moves A->B->A or across calls
 anr_seen=False # independent of any tap: an ANR observed in this call means null/unnamed focus can never count as recovery
 while time.monotonic()<deadline:
  line=focus_line(deadline)
  if time.monotonic()>=deadline:raise TimeoutError('focus result arrived after the deadline; refusing to treat it as recovery or tap')
  if 'Application Not Responding' not in line:
   # Observed race: ANR -> Wait tap -> 'mCurrentFocus=null' -> the same ANR window returns. While recovering, null/unnamed focus is
   # a transient gap, not recovery: keep polling (bounded by the deadline) until a concrete non-ANR window holds focus.
   if not anr_seen or concrete_focus(line):return
   time.sleep(max(0,min(.5,deadline-time.monotonic())));continue
  anr_seen=True
  window=re.search(r'mCurrentFocus=Window\{(\S+) \S+ '+re.escape(SYSTEMUI_ANR_TITLE)+r'\}',line)
  if not window:raise AssertionError('Unexpected ANR dialog: '+line.strip())
  token=window.group(1)
  if token in tapped:time.sleep(max(0,min(1,deadline-time.monotonic())));continue
  write_evidence('artifacts/v11-systemui-anr.txt',line+'\n'+adb('shell','logcat','-d','-b','events','-t','400',deadline=deadline))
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
  tapped.add(token) # recheck focus immediately; polling above is bounded by the deadline
 raise AssertionError('System UI ANR dialog did not clear (or no concrete non-ANR window took focus) before the deadline')
APP_ID='com.whumpo.expomock'
def launch(path='today',restart=False):
 settle_system_ui()
 if restart:adb('shell','am','force-stop',APP_ID)
 adb('shell','am','start','-n',APP_ID+'/.MainActivity');time.sleep(.5)
 adb('shell','am','start','-a','android.intent.action.VIEW','-d','exp+whumpo-expo-mock://?__expo_url=http%3A%2F%2F10.0.2.2%3A'+str(METRO_PORT),APP_ID);time.sleep(1)
 for attempt in range(30):
  ns=nodes()
  dismiss=next((n for n in ns if n.get('text')=='Got it'),None)
  if dismiss is not None:
   x1,y1,x2,y2=map(int,re.findall(r'\d+',dismiss.get('bounds')));tap((x1+x2)//2,(y1+y2)//2);continue
  if any(n.get('text')=='Development Build' for n in ns):
   recent=next((n for n in ns if n.get('text')=='http://10.0.2.2:%d'%METRO_PORT),None)
   if recent is not None:
    x1,y1,x2,y2=map(int,re.findall(r'\d+',recent.get('bounds')));tap((x1+x2)//2,(y1+y2)//2)
   else:adb('shell','am','start','-a','android.intent.action.VIEW','-d','exp+whumpo-expo-mock://?__expo_url=http%3A%2F%2F10.0.2.2%3A'+str(METRO_PORT),APP_ID)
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
 verify_endpoint()
 target = confine(path)
 time.sleep(.9) # Record a settled state after Android ripple/keyboard transitions.
 from PIL import Image
 with tempfile.TemporaryDirectory(dir=OUT, prefix='.whumpo-shot-') as capture:
  png = subprocess.check_output(
   [sys.executable, str(ROOT/'scripts/emu_shot.py'), str(CONSOLE_PORT), capture], text=True
  ).strip()
  raw = Path(png).resolve()
  if raw.parent != Path(capture) or raw.suffix != '.png':
   raise RuntimeError('Emulator console did not return a screenshot in its capture directory')
  with Image.open(raw) as image:
   frame = image.crop((0, 30, 1080, 2370)) if image.size == (1080, 2400) else image
   assert frame.size == (1080, 2340), frame.size
   if target.name in ('02-more.png', '07-more-200pct.png'):
    assert sum(n for n,c in frame.convert('RGB').getcolors(frame.width*frame.height) if c==(48,48,48))>200000, 'More capture must contain the native tile grid'
   with open_evidence(target) as output:
    frame.save(output, format='PNG')
 print('Captured '+str(target),flush=True)
