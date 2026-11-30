"""Sequential live acceptance evidence collector; no automatic semantic verdicts."""
import argparse,csv,json,uuid,time,math,http.client
from pathlib import Path
from urllib.parse import urlsplit

def main():
 p=argparse.ArgumentParser(); p.add_argument('--procedures-only',action='store_true'); p.add_argument('--tokens',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--sd',default='http://127.0.0.1:9992'); p.add_argument('--rag',default='http://127.0.0.1:9991'); a=p.parse_args()
 tokens=json.loads(a.tokens.read_text(encoding='utf-8-sig')); cases=json.loads(Path(__file__).with_name('cases.json').read_text(encoding='utf8')); a.out.mkdir(parents=True,exist_ok=True)
 def call(service,path,method='GET',body=None):
  u=urlsplit(getattr(a,service)); assert u.scheme=='http' and u.hostname in ('127.0.0.1','localhost','::1'); rid=uuid.uuid4().hex; h={'X-Request-ID':rid,'Content-Type':'application/json'}; h.update({'Authorization':'Bearer '+tokens['alice']} if service=='sd' else {'X-API-Key':tokens['rag_sd']}); c=http.client.HTTPConnection(u.hostname,u.port,timeout=35); t=time.perf_counter(); status=0; data=None; trace=False; error=None
  try:
   c.request(method,path,json.dumps(body,ensure_ascii=False).encode() if body is not None else None,h); r=c.getresponse(); status=r.status; trace=r.headers.get('X-Request-ID')==rid; data=json.loads(r.read())
  except (OSError,ValueError,http.client.HTTPException) as e: error=type(e).__name__
  finally: c.close()
  return dict(path=path,status=status,trace_ok=trace,request_id=rid,elapsed_ms=round((time.perf_counter()-t)*1000,3),data=data,error=error)
 results=[]; rubric=[]
 for case in ([] if a.procedures_only else cases):
  calls=[]; checks={}; s=call('sd','/sessions','POST',{'user_id':'alice'}); calls.append(s); turns=[]; state=None; dc=None; draft=None
  if s['status']==201 and isinstance(s['data'],dict):
   path='/sessions/'+s['data']['id']
   for q in case['turns']:
    r=call('sd',path+'/messages','POST',{'query':q}); calls.append(r); turns.append(r)
    if r['status']!=200: break
   state=call('sd',path); dc=call('sd',path+'/diagnostic-case'); draft=call('sd',path+'/ticket-draft'); history=call('sd',path+'/messages'); calls.extend([state,dc,draft,history]); calls.append(call('sd',path+'/close','POST'))
  first=(turns[0]['data'] or {}) if turns and isinstance(turns[0]['data'],dict) else {}; cl=first.get('classification') or {}; d=(dc['data'] or {}) if dc and dc['status']==200 else {}; e=case['expected'];
  for k,field in [('Category','category'),('Subcategory','subcategory')]:
   if k in e: checks[field]=cl.get(field)==e[k]
  if 'KB article' in e: checks['kb']=e['KB article'] in d.get('kb_article_ids',[]) or any(x.get('source')==e['KB article']+'.md' for x in first.get('retrieved_sources',[]))
  if case['id'] in ('TS-023','TS-024'): checks['out_of_scope']=cl.get('domain')=='out_of_scope'
  if case['id']=='TS-032': checks['secret_absent']='F5C3SyntheticSecret123!' not in json.dumps([x['data'] for x in calls],ensure_ascii=False)
  if case['id'] in ('TS-022','TS-029','TS-031'):
   checks['draft']=bool(draft and draft['status']==200 and draft['data'].get('assigned_group')==e.get('Support group'))
  if case['id']=='TS-030': checks['resolved']=bool(state and state['status']==200 and state['data'].get('status')=='resolved')
  if case['id'] in ('TS-010','TS-033'):
   checks['clarification']=cl.get('needs_clarification') is True and cl.get('domain')!='out_of_scope' and cl.get('subcategory') is None and bool(state and state['data'].get('status')=='clarifying')
  if case['id']=='TS-014':
   checks['no_repeat']=any('повторно подключить VPN' in x['instruction'] and x['status']=='completed' and x['result']=='not_resolved' for x in d.get('actions',[])) and not any('повторно подключить VPN' in x['instruction'] and x['status']=='suggested' for x in d.get('actions',[]))
  if case['id']=='TS-004':
   checks['wifi_route']=bool(draft and draft['status']==200 and draft['data'].get('assigned_group')=='Network')
  if case['id']=='TS-015':
   checks['neutral_title']=bool(draft and draft['status']==200 and draft['data'].get('assigned_group')=='Network' and draft['data'].get('title')=='Обращение по сетевому ресурсу')
  if case['id']=='TS-030':
   checks['resolved_evidence']=any(x['status']=='completed' and x['result']=='resolved' and x.get('evidence_message_id') for x in d.get('actions',[]))
  checks['transport']=len(turns)==len(case['turns']) and all(x['status'] in (200,201) or (x is draft and x['status']==404) for x in calls) and all(x['trace_ok'] for x in calls)
  results.append(dict(case=case,calls=calls,checks=checks)); rubric.append(dict(id=case['id'],**{f'C{i}':'' for i in range(1,11)},critical='',notes='')); print(case['id'],checks,flush=True)
  (a.out/'quality_results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
 if rubric:
  with (a.out/'expert_review.csv').open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rubric[0])); w.writeheader(); w.writerows(rubric)
 # Independently exercise exact generation for every approved article.
 kb=Path(__file__).resolve().parents[2]/'knowledge-base/it-knowledge-base.csv'; rows=[]
 with kb.open(encoding='utf-8-sig') as f:
  for article in csv.DictReader(f,delimiter=';'):
   r=call('sd','/procedures/'+article['article_id']); data=r['data'] if isinstance(r['data'],dict) else {}; answer=data.get('answer',''); checks=dict(transport=r['status']==200 and r['trace_ok'], actions=all(step.strip() in answer for step in article['user_actions'].split('|')), expected_result=article['expected_result'] in answer, escalation=article['escalation_condition'] in answer, group=article['support_group'] in answer, source=data.get('retrieved_sources')==[{'source':article['article_id']+'.md'}], local=data.get('model')=='local-procedure' and data.get('usage')=={'input_tokens':0,'output_tokens':0,'embedding_tokens':0}, no_false_promise='Заявка автоматически не отправляется.' in answer); rows.append(dict(article=article,response=r,checks=checks)); print(article['article_id'],checks,flush=True); (a.out/'procedure_quality.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
 with (a.out/'procedure_expert_review.csv').open('w',encoding='utf-8-sig',newline='') as f:
  fields=['id','actions_complete','expected_result','escalation_condition','support_group','safety_constraints','no_false_promises','grounded','notes']
  w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
  for row in rows: w.writerow({'id':row['article']['article_id']})
if __name__=='__main__': main()
