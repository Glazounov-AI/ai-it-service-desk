"""Loopback-only synthetic provider. No external calls; never use with real index."""
import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if not 0 < n <= 2_000_000:
                self.send_error(400); return
            body = json.loads(self.rfile.read(n))
            route = self.path
            if route not in ('/v1/embeddings', '/v1/chat/completions'):
                self.send_error(404); return
            structured = bool(body.get('response_format'))
            kind = 'embedding' if route.endswith('embeddings') else 'classification' if structured else 'completion'
            delay = getattr(self.server.args, kind + '_delay')
            time.sleep(delay)
            status = self.server.args.error_status if self.server.args.error_stage == kind else 200
            model = body.get('model', 'synthetic')
            if status != 200:
                result = {'error': {'message': 'Synthetic fault', 'type': 'server_error'}}
            elif kind == 'embedding':
                result = {'object':'list','model':model,'data':[{'object':'embedding','index':0,'embedding':[1.0]+[0.0]*1535}],'usage':{'prompt_tokens':1,'total_tokens':1}}
            else:
                if structured:
                    q = json.loads(body['messages'][-1]['content'])['query'].lower()
                    if 'борщ' in q:
                        candidate = dict(domain='out_of_scope',category=None,subcategory=None,intent='unknown',confidence=.95,needs_clarification=False)
                    elif 'почтовый клиент' in q:
                        candidate = dict(domain='it_support',category='EMAIL',subcategory='OUTLOOK_START',intent='report_issue',confidence=.95,needs_clarification=False)
                    else:
                        candidate = dict(domain='uncertain',category=None,subcategory=None,intent='unknown',confidence=.5,needs_clarification=True)
                    content = json.dumps(candidate)
                else:
                    content = 'Синтетический ответ для проверки транспорта; не оценка качества.'
                result = {'id':'chatcmpl-mock','object':'chat.completion','created':0,'model':model,'choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':content}}],'usage':{'prompt_tokens':10,'completion_tokens':5,'total_tokens':15}}
            raw = json.dumps(result).encode()
            print(f'synthetic stage={kind} status={status} delay={delay}',flush=True)
            self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw)
        except (ValueError, KeyError, TypeError, OSError):
            return

def main():
    p=argparse.ArgumentParser()
    for kind in ('embedding','classification','completion'):
        p.add_argument('--'+kind+'-delay',type=float,default=.05)
    p.add_argument('--error-stage',choices=('none','embedding','classification','completion'),default='none')
    p.add_argument('--error-status',type=int,choices=(429,503),default=503)
    a=p.parse_args()
    if any(not 0 <= getattr(a,k+'_delay') <= 60 for k in ('embedding','classification','completion')): p.error('delay must be 0..60')
    server=ThreadingHTTPServer(('127.0.0.1',9993),Handler); server.args=a
    print('Synthetic provider on 127.0.0.1:9993',flush=True); server.serve_forever()
if __name__=='__main__': main()
