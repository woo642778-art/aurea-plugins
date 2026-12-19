import sys,os,json,glob,time,base64
sys.path.insert(0,os.path.expanduser("~/workspace/custom-connectors/custom.aurea/bin"))
from aurea_mcp import Client,text_of
root=os.path.expanduser("~/workspace/aurea-plugins")
dirs=[]
for b in ["sx_missing2","cx_missing2","suites_missing2","extra_missing"]:
 for p in sorted(glob.glob(os.path.join(root,"claude-src",b,"*/plugin.json"))): dirs.append(os.path.dirname(p))
print("total",len(dirs),flush=True)
logpath=os.path.join(root,"docs/install_new_log.jsonl")
done=set()
if os.path.exists(logpath):
 for line in open(logpath):
  r=json.loads(line)
  if r.get("ok"): done.add(r["dir"])
log=open(logpath,"a"); c=Client(); ok=fail=skip=0
for i,base in enumerate(dirs):
 rel=os.path.relpath(base,root)
 if rel in done: skip+=1; continue
 files=[]
 for r,_,fns in os.walk(base):
  for fn in fns:
   if fn.startswith("."): continue
   p=os.path.join(r,fn)
   try: files.append({"path":os.path.relpath(p,base),"text":open(p,encoding="utf-8").read()})
   except UnicodeDecodeError: files.append({"path":os.path.relpath(p,base),"base64":base64.b64encode(open(p,"rb").read()).decode()})
 good=False; txt=""
 for attempt in range(4):
  try:
   txt=text_of(c.tool("install_plugin",{"files":files}))
   good='"ok":true' in txt or '"installed":true' in txt
   if good: break
   if "busy" in txt or "queue is full" in txt: time.sleep(20); continue
   break
  except Exception as e:
   txt=f"EXC {e}"; time.sleep(10)
   try: c=Client()
   except Exception: pass
 log.write(json.dumps({"dir":rel,"ok":good,"msg":txt[:400]})+"\n"); log.flush()
 if good: ok+=1
 else: fail+=1; print("FAIL",rel,txt[:220],flush=True)
 if (i+1)%50==0: print(f"progress {i+1}/{len(dirs)} ok={ok} fail={fail} skip={skip}",flush=True)
print(f"DONE ok={ok} fail={fail} skip={skip}",flush=True)
