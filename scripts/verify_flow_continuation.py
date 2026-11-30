"""Explicit continuation after the documented Android UIAutomator idle blocker.
Not a replacement or passing claim for the full verify_flow.py run.
Start from Today after the first approval in that failed run.
It never clears app data and never touches artifacts/flow-verification.json (the full-flow report);
it writes only <evidence root>/artifacts/v11-flow-continuation.json, where the evidence root is WHUMPO_EVIDENCE_ROOT
(default: the checkout), the same root as its captures; a custom-root run never touches the checkout's report.
"""
from pathlib import Path
import json,sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from device import clear_evidence, verify_endpoint, write_evidence
FULL_REPORT="'artifacts/flow-verification.json'"
RESET_STEP="clear_evidence("+FULL_REPORT+")"
FINAL_STEP="write_evidence("+FULL_REPORT+",json.dumps({'passed':True,'checks':log},indent=2));print('PASS',len(log),'checks',flush=True)"
RESUME_AT="click('Review 1 decision',True);"
SCOPE='Continuation from one-approval Today. Only verify_flow.py checks the full flow.'
class SplitError(RuntimeError):
 """verify_flow.py no longer has the layout the continuation relies on."""
def split_source(source):
 """Return (prefix, tail) of verify_flow.py. prefix = helpers/assertions before the full run's reset (report delete, pm clear);
 tail = steps after the first approval WITHOUT the full run's final report/print step (main() writes the scoped continuation
 report itself, atomically, after the tail succeeds). Every check raises SplitError unconditionally (never `assert`, which
 python -O strips) before anything is executed: each marker must occur exactly once, in order, the final step must be the last
 statement, and the executed prefix and tail must contain no app-data clear or full-flow report reference."""
 reset=RESET_STEP
 for name,marker in (('reset',reset),('resume',RESUME_AT),('final report',FINAL_STEP)):
  if source.count(marker)!=1:raise SplitError('verify_flow.py layout changed: %s marker occurs %d times (expected 1); continuation cannot split it safely'%(name,source.count(marker)))
 if not source.index(reset)<source.index(RESUME_AT)<source.index(FINAL_STEP):raise SplitError('verify_flow.py layout changed: markers are out of order')
 if not source.rstrip().endswith(FINAL_STEP):raise SplitError('verify_flow.py layout changed: the final report step is not the last statement')
 prefix=source.split(reset,1)[0]
 tail=source.split(RESUME_AT,1)[1].rsplit(FINAL_STEP,1)[0]
 if 'flow-verification.json' in prefix+tail or "'pm','clear'" in prefix+tail or 'unlink' in prefix:raise SplitError('continuation must not clear app data or use the full-flow report')
 return prefix,tail
def main():
 # Ownership of an isolated endpoint and its sandbox is proven BEFORE any evidence is created or deleted, so a rejected invocation
 # leaves earlier reports intact.
 verify_endpoint()
 report='artifacts/v11-flow-continuation.json'
 # Invalidate any earlier continuation pass next: before the source is read or split and before any screenshot or device action.
 # A pass exists only if the complete scoped report is written, as the very last operation, after every check succeeded.
 clear_evidence(report)
 source=(root/'scripts/verify_flow.py').read_text()
 prefix,tail=split_source(source)
 scope={'__file__':str(root/'scripts/verify_flow.py')};exec(prefix,scope)
 scope['shot']('screenshots/android/L2-34-today-one-approval.png');scope['shot']('screenshots/android/P-04-today-after-one-approval.png')
 # The existing circular Reviews header target is stable at this viewport. No data
 # is injected: this is the same visible button normally located through UIA.
 scope['tap'](954,194)
 scope['check']('1 decision needs you','Needs your decision','Approved')
 scope['log'].append('Entered Reviews using its visible header target after UIAutomator could not idle on Today; Today copy was visually reviewed from native captures, not automatically asserted here.')
 exec(tail,scope)
 log=scope['log'];print('PASS',len(log),'checks',flush=True)
 write_evidence(report,json.dumps({'passed':True,'checks':log,'scope':SCOPE},indent=2))
if __name__=='__main__':main()
