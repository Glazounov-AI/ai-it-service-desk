"""F5C.2 synthetic benchmark; standard library only."""
import argparse
import http.client
import threading
import time
from urllib.parse import urlsplit

class Transport:
    def __init__(self, reuse):
        self.reuse = reuse
        self.local = threading.local()

    def request(self, req, metrics):
        u = urlsplit(req.full_url)
        if u.scheme != 'http' or u.hostname not in ('127.0.0.1', 'localhost', '::1'):
            raise ValueError('Direct benchmark transport requires loopback HTTP')
        key = (u.hostname, u.port or 80)
        pool = getattr(self.local, 'pool', None)
        if pool is None:
            pool = self.local.pool = {}
        conn = pool.get(key) if self.reuse else None
        if conn is None:
            conn = http.client.HTTPConnection(*key, timeout=35)
            if self.reuse:
                pool[key] = conn
        try:
            metrics['connection_reused'] = conn.sock is not None
            t = time.perf_counter()
            if conn.sock is None:
                conn.connect()
            metrics['connect_ms'] = (time.perf_counter()-t)*1000
            t = time.perf_counter()
            conn.request(req.method, u.path + ('?' + u.query if u.query else ''), req.data, dict(req.header_items()))
            metrics['send_ms'] = (time.perf_counter()-t)*1000
            t = time.perf_counter()
            response = conn.getresponse()
            metrics['headers_ms'] = (time.perf_counter()-t)*1000
            t = time.perf_counter()
            data = response.read()
            metrics['read_ms'] = (time.perf_counter()-t)*1000
            return response.status, response.headers.get('X-Request-ID',''), data
        except BaseException:
            conn.close()
            pool.pop(key, None)
            raise
        finally:
            if not self.reuse:
                conn.close()

import csv
import json
import math
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

KEYS = ('input_tokens', 'output_tokens', 'embedding_tokens')
PROFILES = {'local': [(100,1),(300,5),(500,10),(1000,20)], 'retrieve': [(30,3)], 'query': [(20,2)], 'classify': [(20,2)], 'consult': [(30,3)], 'mixed': [(100,5)], 'offline': [(20,5)], 'limit': [(8,1)], 'fault': [(3,1)], 'recovery': [(3,1)]}

def percentile(values, p):
    return sorted(values)[max(0, math.ceil(len(values)*p)-1)] if values else None

def usage(data):
    if not isinstance(data, dict):
        return {}
    parts = [data.get('usage') or {}, (data.get('classification') or {}).get('generation_usage') or {}]
    return {k: sum(x[k] for x in parts if type(x.get(k)) is int) for k in KEYS if any(type(x.get(k)) is int for x in parts)}

def diagnostics(data, status, label):
    d = data if isinstance(data, dict) else {}
    c = d.get('classification') or {}
    reason = c.get('generation_reason')
    generation_status = c.get('generation_http_status')
    known = usage(d)
    unknown = status not in (200, 201, 401, 403, 404, 429)
    if generation_status is not None and (generation_status != 200 or not c.get('generation_usage')):
        unknown = True
    if reason in ('generation_timeout', 'generation_connection_error', 'generation_http_error', 'invalid_generation_response') and not c.get('generation_usage'):
        unknown = True
    if label == 'fallback' or any(v is None for v in (d.get('usage') or {}).values()):
        unknown = True
    return dict(generation_reason=reason, generation_http_status=generation_status,
                classification_method=c.get('method'), classification_domain=c.get('domain'),
                classification_subcategory=c.get('subcategory'), confidence=c.get('confidence'),
                usage_unknown=unknown)

class Benchmark:
    def __init__(self, args, tokens):
        self.args, self.tokens = args, tokens
        mode = getattr(args, "transport", "legacy")
        self.transport = None if mode == "legacy" else Transport(mode == "reuse")

    def scenario(self, index, mode):
        rows = []
        start = time.perf_counter()
        owner, other = ('alice','bob') if index % 2 == 0 else ('bob','alice')
        def call(service, path, method='GET', body=None, who=owner, expected=(200,), check=lambda d: True, label=None):
            rid = uuid.uuid4().hex
            headers = {'X-Request-ID': rid, 'Content-Type':'application/json'}
            if service == 'sd':
                headers['Authorization'] = 'Bearer ' + self.tokens[who]
            else:
                headers['X-API-Key'] = self.tokens[who if who.startswith('rag_') else 'rag_sd']
            req = Request(getattr(self.args, service)+path, data=json.dumps(body, ensure_ascii=False).encode() if body is not None else None, headers=headers, method=method)
            t = time.perf_counter(); status = 0; returned = ''; data = None; transport_error = None
            metrics = dict(connection_reused=None, connect_ms=None, send_ms=None, headers_ms=None, read_ms=None)
            try:
                if self.transport is not None:
                    status, returned, raw = self.transport.request(req, metrics)
                    data = json.loads(raw)
                else:
                    try:
                        response = urlopen(req, timeout=35)
                    except HTTPError as exc:
                        response = exc
                    with response:
                        status = response.status; returned = response.headers.get('X-Request-ID',''); data = json.loads(response.read())
            except (OSError, URLError, ValueError, http.client.HTTPException) as exc:
                transport_error = type(exc).__name__ + (":" + type(exc.reason).__name__ if isinstance(exc, URLError) else "")
            elapsed = (time.perf_counter()-t)*1000
            try:
                ok = status in expected and returned == rid and bool(check(data))
            except (TypeError, KeyError, AttributeError, IndexError):
                ok = False
            rows.append(dict(scenario=index, **metrics, transport_error=transport_error, operation=label or path, status=status, passed=ok, elapsed_ms=round(elapsed,3), request_id=rid, trace_ok=returned==rid, usage=usage(data), **diagnostics(data,status,label), model=data.get('model') if isinstance(data,dict) else None))
            return data if ok else None
        q = 'VPN подключён, но корпоративные ресурсы недоступны.'
        ragbody = {'query':q,'mode':'it_service_desk','sources':['KB-011.md']}
        if mode == 'mixed':
            mode = 'consult' if index % 10 == 0 else 'local'
        if mode in ('local','offline'):
            s = call('sd','/sessions','POST',{'user_id':other},expected=(201,),check=lambda d:d['user_id']==owner,label='session_create')
            if s:
                p = '/sessions/'+s['id']
                call('sd',p+'/messages',check=lambda d:d==[],label='empty_history')
                call('sd',p,who=other,expected=(404,),label='foreign_session')
                call('sd',p+'/messages','POST',{'query':'Мне нужны права локального администратора.'},check=lambda d:d['model']=='local-decision' and not any(usage(d).values()),label='local_diagnostic')
                call('sd',p+'/diagnostic-case',check=lambda d:d['subcategory']=='PERMISSIONS',label='case')
                call('sd',p+'/ticket-draft',check=lambda d:d['user_id']==owner and d['assigned_group']=='Identity & Access',label='draft')
                call('sd',p+'/ticket-draft',who=other,expected=(404,),label='foreign_draft')
                call('sd',p+'/messages',check=lambda d:len(d)==2,label='history')
                call('sd',p+'/close','POST',check=lambda d:d['status']=='closed',label='close')
        elif mode == 'retrieve':
            call('rag','/retrieve','POST',ragbody,check=lambda d:bool(d['chunks']) and all(c['source']=='KB-011.md' for c in d['chunks']) and d['usage']['output_tokens']==0)
        elif mode == 'query':
            call('rag','/query','POST',ragbody,check=lambda d:bool(d['answer']) and bool(d['retrieved_sources']))
        elif mode == 'classify':
            call('sd','/consult','POST',{'query':'Как приготовить борщ?'},check=lambda d:d['classification']['domain']=='out_of_scope' and d['classification']['method']=='llm',label='classify')
        elif mode in ('consult','recovery'):
            call('sd','/consult','POST',{'query':'Почтовый клиент зависает на заставке при открытии.'},check=lambda d:d['classification']['subcategory']=='OUTLOOK_START' and bool(d['retrieved_sources']) and all(c['source']=='KB-007.md' for c in d['retrieved_sources']),label='consult')
        elif mode == 'fault':
            call('rag','/generate','POST',{'profile':'it_service_desk_classifier','input':{'query':'Как приготовить борщ?'}},expected=(503,504))
            call('rag','/query','POST',ragbody,expected=(503,504))
            call('sd','/consult','POST',{'query':'Как приготовить борщ?'},check=lambda d:d['classification']['method']!='llm',label='fallback')
        elif mode == 'limit':
            # Missing source avoids provider calls; still passes through limiter.
            call('rag','/retrieve' if index%2==0 else '/query','POST',{**ragbody,'sources':['KB-F5C2-NONEXISTENT.md']},expected=(200,429),label='shared_limit')
        return rows, (time.perf_counter()-start)*1000

def summarize(rows, wall):
    times=[r['elapsed_ms'] for r in rows]
    return dict(count=len(rows), passed=sum(r['passed'] for r in rows), p50=percentile(times,.5),p95=percentile(times,.95),p99=percentile(times,.99),maximum=max(times,default=0),rps=len(rows)/wall if wall else 0, http500=sum(r['status']==500 for r in rows), trace_failures=sum(not r['trace_ok'] for r in rows), usage={k:sum(r['usage'].get(k,0) for r in rows) for k in KEYS}, unknown_usage=sum(r['usage_unknown'] for r in rows))

def main():
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=PROFILES); p.add_argument('--tokens',required=True,type=Path); p.add_argument('--out',required=True,type=Path); p.add_argument('--sd',default='http://127.0.0.1:9992'); p.add_argument('--rag',default='http://127.0.0.1:9991'); p.add_argument('--count',type=int); p.add_argument('--workers',type=int); p.add_argument("--transport", choices=("legacy", "fresh", "reuse"), default="legacy"); a=p.parse_args()
    if (a.count is None)!=(a.workers is None) or (a.count is not None and not (1<=a.count<=10000 and 1<=a.workers<=100)):
        p.error('provide both positive count and workers (max 10000/100)')
    if a.mode=='limit' and (a.count is not None or a.workers is not None): p.error('limit uses fixed 8 sequential calls')
    tokens=json.loads(a.tokens.read_text(encoding='utf-8-sig')); b=Benchmark(a,tokens); a.out.mkdir(parents=True,exist_ok=True)
    failed=False
    for count,workers in ([(a.count,a.workers)] if a.count else PROFILES[a.mode]):
        if a.mode=='limit':
            # Start in a fresh fixed minute window; no competing traffic allowed.
            time.sleep(60-time.time()%60+0.5)
        t=time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results=list(pool.map(lambda i:b.scenario(i,a.mode),range(count)))
        wall=time.perf_counter()-t; rows=[r for rs,_ in results for r in rs]; summary=summarize(rows,wall)
        summary['expected_requests'] = count * (9 if a.mode in ('local','offline') else 3 if a.mode == 'fault' else 1) if a.mode != 'mixed' else sum(1 if i%10==0 else 9 for i in range(count))
        summary['missing_requests'] = max(0, summary['expected_requests']-len(rows))
        summary['scenario_p95_ms']=percentile([v for _,v in results],.95)
        summary['operations']={op:summarize([r for r in rows if r['operation']==op],wall) for op in sorted({r['operation'] for r in rows})}
        if a.mode=='limit': summary['limit_pass']=[r['status'] for r in rows]==[200]*5+[429]*3 and wall<59
        failed |= bool(summary['missing_requests']) or summary['passed']!=len(rows) or not summary.get('limit_pass',True)
        stem=a.out/f'{a.mode}_{count}_{workers}_{uuid.uuid4().hex[:8]}'
        stem.with_suffix('.json').write_text(json.dumps({'transport':a.transport,'mode':a.mode,'count':count,'workers':workers,'summary':summary,'rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
        with stem.with_suffix('.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        stem.with_suffix('.md').write_text('# '+a.mode+'\n\n| Operation | N | Pass | p95 ms | Max ms |\n|---|---:|---:|---:|---:|\n'+''.join(f'| {op} | {s["count"]} | {s["passed"]} | {s["p95"]} | {s["maximum"]} |\n' for op,s in summary['operations'].items()),encoding='utf-8')
        print(stem.name, json.dumps({k:v for k,v in summary.items() if k!='operations'},ensure_ascii=False),flush=True)
    return int(failed)

if __name__=='__main__':
    raise SystemExit(main())
