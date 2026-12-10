"""Complete the remaining level-0 community reports with Groq qwen/qwen3.8-27b.

Gemini went down (503s) after the first 5 of 114 reports were written, so the
rest are generated with Groq's OpenAI-compatible chat API on the same official
sort_context / COMMUNITY_REPORT_PROMPT / CommunityReportResponse pipeline used
by the `reports` stage of benchmark_microsoft_graphrag.py, so all 114 reports
share one context/prompt/schema configuration. Writes the same JSON shape into
reports/{community_id}.json and skips files that already exist.

Run in .venv-msgraphrag. Paces itself against the free-tier rolling windows
(1000 requests / ~3 min, 8000 tokens / short window) using the response
headers, backs off on 429/5xx.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MODEL='groq/qwen/qwen3.8-27b'
GROQ_URL='https://api.groq.com/openai/v1/chat/completions'
# Measured report completions top out around ~800 tokens; 1536 gives margin
# without forcing finish_reason=length retries.
MAX_OUTPUT_TOKENS=1536
REQUEST_LIMIT=1000
TOKEN_LIMIT=8000
REQUESTS_MAX_ATTEMPTS=8
CONTEXT_TOKENS=8000
# Groq free tier caps qwen/qwen3.8-27b at 7000 input tokens per minute (ITPM)
# and rejects any single request whose input exceeds it (HTTP 413 "reduce your
# message size"). A few communities' official 8000-token report context plus
# the ~1900-token prompt template fits no window, so those fall back to a
# reduced 4800-token context budget and are tagged context_truncated=true in
# their JSON. The 8000-token pipeline stays the default for all others.
# Calibrated against Groq's actual tokenizer on the largest community:
# 4200 context + 600-word prompt requested 7077 Groq tokens (>7000 ITPM) and
# 413'd; 4000 context + 400-word prompt requested 6835 and cleared, with
# ~905 completion tokens (< 1000 OTPM, so no OTPM reservation 429 either).
# Local tiktoken undercounts vs Groq by ~16%; 5900*1.16 = 6844 < 7000 ITPM.
FALLBACK_CONTEXT_TOKENS=4000
FALLBACK_REPORT_WORDS=400
MAX_INPUT_TOKENS=5900


def parse_reset(value):
    """Parse Groq reset headers like '2m52.8s' or '187ms' into seconds."""
    value=value.strip().rstrip('s')
    total=0.0;current=''
    for char in value:
        if char.isdigit():current+=char
        else:
            if current:total+=float(current)
            current=''
            total*=60 if char=='m' else 1 if char=='h' else 1/60
    if current:total+=float(current)
    return total


class GroqClient:
    """OpenAI-compatible Groq chat with free-tier pacing and bounded backoff."""

    def __init__(self,key):
        self.key=key
        self.token_deadline=0.0
        self.token_budget=TOKEN_LIMIT
        self.request_deadline=0.0
        self.request_budget=REQUEST_LIMIT
        self.requests_made=0

    def _pace(self,needed_tokens):
        """Sleep until the rolling windows we believe are in effect can cover the call."""
        now=time.monotonic()
        if self.requests_made+1>=self.request_budget and self.request_deadline>now:
            wait=self.request_deadline-now+0.25
            print(json.dumps(dict(event='pace',kind='requests',wait_s=round(wait,1))),flush=True)
            time.sleep(wait)
        if self.requests_made+1>=self.request_budget:
            self.requests_made=0;self.request_budget=REQUEST_LIMIT
            # New request window is not observable locally; let the server's 429
            # headers tell us if we misjudged.
        if needed_tokens>=self.token_budget and self.token_deadline>now:
            wait=self.token_deadline-now+0.25
            print(json.dumps(dict(event='pace',kind='tokens',wait_s=round(wait,1))),flush=True)
            time.sleep(wait)
        if needed_tokens>=self.token_budget:
            self.token_budget=TOKEN_LIMIT;self.token_deadline=0.0

    def chat(self,prompt,needed_tokens,retries=6):
        for attempt in range(retries):
            self._pace(needed_tokens)
            payload=dict(model='qwen/qwen3.8-27b',
                messages=[dict(role='user',content=prompt)],
                temperature=0,max_tokens=MAX_OUTPUT_TOKENS,
                response_format=dict(type='json_object'))
            request=urllib.request.Request(GROQ_URL,data=json.dumps(payload).encode(),
                headers={'Authorization':'Bearer '+self.key,'Content-Type':'application/json',
                    'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) laya-research/1.0'})
            started=time.perf_counter()
            try:
                with urllib.request.urlopen(request,timeout=300) as response:
                    body=json.load(response)
                    self._apply_headers(dict((k.lower(),v) for k,v in response.headers.items()),body.get('usage',{}))
                    self.requests_made+=1
                    return body
            except urllib.error.HTTPError as error:
                body=error.read().decode('utf8',errors='replace')[:500]
                headers=dict((k.lower(),v) for k,v in error.headers.items())
                if error.code==429:
                    retry_after=headers.get('retry-after')
                    if retry_after:
                        delay=float(retry_after)
                    else:
                        # ITPM 429s carry "Please try again in Xs" in the body.
                        import re as _re
                        match=_re.search(r'try again in ([\d.]+)s',body)
                        if match:
                            delay=float(match.group(1))
                        else:
                            tokens=parse_reset(headers.get('x-ratelimit-reset-tokens','1s'))
                            requests=parse_reset(headers.get('x-ratelimit-reset-requests','1s'))
                            delay=min(max(tokens,requests),60)
                    delay=max(delay,2.0);delay=min(delay,120.0)
                    self._apply_headers(headers,{},force_reset=True)
                    # The 429 is usually the model-level ITPM window (~60s), not
                    # the org-level x-ratelimit-reset-tokens (~minutes); do not
                    # let the pacer stall until the org window resets.
                    self.token_deadline=min(self.token_deadline,time.monotonic()+90.0)
                    print(json.dumps(dict(event='rate_limit',attempt=attempt+1,sleep_s=round(delay,1),detail=body[:200])),flush=True)
                    time.sleep(delay)
                    continue
                if error.code in (400,403,413) and 'rate_limit_exceeded' in body and attempt<REQUESTS_MAX_ATTEMPTS-1:
                    # 413 "Request too large ... ITPM" means the 60s input window
                    # is full; a full-minute backoff, then the window has a real
                    # chance of having cleared.
                    delay=60.0
                    print(json.dumps(dict(event='input_too_large',http_status=error.code,attempt=attempt+1,sleep_s=delay,detail=body[:200])),flush=True)
                    time.sleep(delay)
                    continue
                if error.code>=500 and attempt<REQUESTS_MAX_ATTEMPTS-1:
                    delay=min(2**(attempt+1),30)
                    print(json.dumps(dict(event='server_error',http_status=error.code,attempt=attempt+1,sleep_s=delay,detail=body[:200])),flush=True)
                    time.sleep(delay)
                    continue
                raise RuntimeError(f'Groq HTTP {error.code}: {body}')
            except Exception as error:
                if attempt<REQUESTS_MAX_ATTEMPTS-1:
                    delay=min(2**(attempt+1),30)
                    print(json.dumps(dict(event='transport_error',error=str(error)[:200],attempt=attempt+1,sleep_s=delay)),flush=True)
                    time.sleep(delay)
                    continue
                raise

    def _apply_headers(self,headers,usage,force_reset=False):
        # The binding constraint is the model-level ITPM window (~60s), not the
        # org-level x-ratelimit-reset-* (up to minutes). Cap the local pacer
        # deadlines so it polls instead of stalling, and let the 429 handler's
        # accurate "try again in Xs" do the precise waiting.
        token_remaining=headers.get('x-ratelimit-remaining-tokens')
        token_reset=headers.get('x-ratelimit-reset-tokens')
        if token_remaining is not None:
            self.token_budget=int(token_remaining)
            if force_reset or self.token_budget<TOKEN_LIMIT//2:
                self.token_deadline=time.monotonic()+min(parse_reset(token_reset or '1s'),90.0)
        request_remaining=headers.get('x-ratelimit-remaining-requests')
        request_reset=headers.get('x-ratelimit-reset-requests')
        if request_remaining is not None:
            self.request_budget=int(request_remaining)
            if force_reset or self.request_budget<REQUEST_LIMIT//2:
                self.request_deadline=time.monotonic()+min(parse_reset(request_reset or '3m'),90.0)


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'artifacts/cache/microsoft_graphrag')
    parser.add_argument('--groq-key-file',type=Path,help='File containing the Groq Bearer key')
    args=parser.parse_args();out=args.output
    os.environ['TIKTOKEN_CACHE_DIR']=str(out/'tokenizer_cache')
    import pandas as pd
    from graphrag.prompts.index.community_report import COMMUNITY_REPORT_PROMPT
    from graphrag.index.operations.summarize_communities.community_reports_extractor import CommunityReportResponse
    from graphrag.index.operations.summarize_communities.graph_context.sort_context import sort_context
    from graphrag.tokenizer.get_tokenizer import get_tokenizer
    key=args.groq_key_file.read_text().strip() if args.groq_key_file else os.environ.get('GROQ_API_KEY')
    if not key:raise SystemExit('Missing Groq key; supply --groq-key-file or GROQ_API_KEY')
    client=GroqClient(key)
    tokenizer=get_tokenizer()
    entities=pd.read_parquet(out/'entities.parquet')
    relationships=pd.read_parquet(out/'relationships.parquet')
    groups=json.loads((out/'communities.json').read_text())['groups']
    directory=out/'reports';directory.mkdir(exist_ok=True)
    completed=failed=0
    failures=[]
    for i,group in enumerate(groups):
        path=directory/f"{group['id']}.json"
        if path.exists():
            continue
        cid=group['id']
        members=set(group['nodes'])
        selected=entities[entities.title.isin(members)].sort_values('degree',ascending=False)
        rels=relationships[relationships.source.isin(members)&relationships.target.isin(members)].sort_values('rank',ascending=False)
        edges=rels[['human_readable_id','source','target','description','rank']].rename(columns={'rank':'combined_degree'}).to_dict('records')
        local_context=[dict(title=r.title,node_details=dict(human_readable_id=r.human_readable_id,title=r.title,description=r.description),edge_details=edges if j==0 else []) for j,r in enumerate(selected.itertuples())]
        context_budget=CONTEXT_TOKENS
        truncated_context=False
        source=sort_context(local_context,tokenizer,max_context_tokens=context_budget)
        prompt=COMMUNITY_REPORT_PROMPT.format(input_text=source,max_report_length=600)
        needed=max(1,tokenizer.num_tokens(prompt)+MAX_OUTPUT_TOKENS)
        if tokenizer.num_tokens(prompt)>MAX_INPUT_TOKENS:
            # Pre-check: the full official prompt exceeds the Groq ITPM window.
            # Fall back to a reduced context budget and tag the report so this
            # departure is auditable. This only affects the few communities
            # whose official 8000-token context cannot fit a 7000-token window.
            context_budget=FALLBACK_CONTEXT_TOKENS
            truncated_context=True
            source=sort_context(local_context,tokenizer,max_context_tokens=context_budget)
            prompt=COMMUNITY_REPORT_PROMPT.format(input_text=source,max_report_length=FALLBACK_REPORT_WORDS)
            needed=max(1,tokenizer.num_tokens(prompt)+MAX_OUTPUT_TOKENS)
            print(json.dumps(dict(event='context_fallback',community=cid,budget=context_budget,needed_input_tokens=needed)),flush=True)
        ok=False
        for gen_attempt in range(3):
            started=time.perf_counter()
            result=client.chat(prompt,needed)
            choice=result['choices'][0]
            content=choice['message']['content']
            if choice.get('finish_reason')=='length':
                print(json.dumps(dict(event='truncated_report',community=cid,attempt=gen_attempt+1,usage=result.get('usage')),),flush=True)
                continue
            try:
                report=CommunityReportResponse.model_validate_json(content).model_dump()
            except Exception as error:
                print(json.dumps(dict(event='invalid_report_json',community=cid,attempt=gen_attempt+1,detail=str(error)[:200])),flush=True)
                continue
            mentioned=[name for name in members if name.casefold() in json.dumps(report,ensure_ascii=False).casefold()]
            if not mentioned or 'Verdant Oasis Plaza' in json.dumps(report):
                print(json.dumps(dict(event='ungrounded_report',community=cid,attempt=gen_attempt+1,example_copy='Verdant Oasis Plaza' in json.dumps(report))),flush=True)
                continue
            path.write_text(json.dumps(dict(report=report,model=MODEL,seconds=time.perf_counter()-started,
                source_sha256=hashlib.sha256(source.encode()).hexdigest(),input_tokens=tokenizer.num_tokens(source),
                mentioned_members=mentioned,usage=result.get('usage',{}),
                **({'context_truncated':True,'context_budget':context_budget} if truncated_context else {})),indent=2),encoding='utf8')
            completed+=1;ok=True
            print(json.dumps(dict(event='report_groq',community=cid,completed=completed,total=len(groups),
                seconds=round(time.perf_counter()-started,2),input_tokens=tokenizer.num_tokens(source),
                usage=result.get('usage'),mentioned=len(mentioned))),flush=True)
            break
        if not ok:
            failed+=1;failures.append(cid)
            print(json.dumps(dict(event='report_failed',community=cid)),flush=True)
        if (i+1)%10==0:
            print(json.dumps(dict(event='progress',processed=i+1,total=len(groups),completed=completed,failed=failed,remaining=len(groups)-i-1)),flush=True)
    print(json.dumps(dict(event='done',completed=completed,failed=failed,failures=failures,
        reports_present=sum(1 for _ in directory.glob('*.json')))),flush=True)


if __name__=='__main__':main()
