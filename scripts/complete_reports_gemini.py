"""Complete the remaining level-0 community reports with Gemini gemini-3.5-flash-lite.

Drop-in Gemini counterpart to complete_reports_groq.py. The Groq fallback stopped
at 44/114 on its free-tier daily token cap; this resumes the remaining 70 on
Gemini instead. It reuses the SAME official sort_context / COMMUNITY_REPORT_PROMPT
/ CommunityReportResponse pipeline (and the same 8000-token context / 4000-token
fallback + context_truncated tag) so all 114 reports share one
context/prompt/schema configuration, the same way complete_reports_groq.py did.
It skips reports/{community_id}.json that already exist, backs off on
429/5xx (the 503s that killed the original Gemini run), and applies the same
ungrounded ("Verdant Oasis Plaza") guard.

Run in .venv-msgraphrag. Supply a key via --gemini-key-file (private, never
saved into results) or GEMINI_API_KEY.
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

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'gemini-3.5-flash-lite'
GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta/models/' + MODEL + ':generateContent'
# Match complete_reports_groq.py so all 114 reports share one config.
MAX_OUTPUT_TOKENS = 8192          # Gemini's maxOutputTokens (its native ceiling, not Groq's)
CONTEXT_TOKENS = 8000
FALLBACK_CONTEXT_TOKENS = 4000
FALLBACK_REPORT_WORDS = 400
MAX_INPUT_TOKENS = 5900           # keep the pre-check + fallback tagging consistent
GEN_ATTEMPTS = 3
HTTP_RETRIES = 6
HTTP_BACKOFF = (30, 60, 120, 120, 120, 120)   # 429/5xx backoff ladder (the original 503s)


def gemini_chat(key, prompt, retries=HTTP_RETRIES):
    """OpenAI-style: return a dict shaped like {'choices':[{'message':{'content':..., 'finish_reason':...}}], 'usage':...}."""
    schema = None
    from graphrag.index.operations.summarize_communities.community_reports_extractor import CommunityReportResponse
    schema = CommunityReportResponse.model_json_schema()
    payload = dict(
        contents=[dict(parts=[dict(text=prompt)])],
        generationConfig=dict(temperature=0, maxOutputTokens=MAX_OUTPUT_TOKENS,
                             responseMimeType='application/json', responseJsonSchema=schema))
    request = urllib.request.Request(GEMINI_URL, data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json', 'x-goog-api-key': key,
                 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) laya-research/1.0'})
    for attempt in range(len(HTTP_BACKOFF)):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                body = json.load(response)
            cand = (body.get('candidates') or [{}])[0]
            text = ''.join(p.get('text', '') for p in cand.get('content', {}).get('parts', []))
            usage = body.get('usageMetadata') or {}
            return dict(choices=[dict(message=dict(content=text),
                                       finish_reason=cand.get('finishReason', 'STOP'))],
                        usage=dict(prompt_tokens=usage.get('promptTokenCount'),
                                   completion_tokens=usage.get('candidatesTokenCount'),
                                   total_tokens=usage.get('totalTokenCount')))
        except urllib.error.HTTPError as error:
            detail = error.read().decode('utf8', errors='replace').replace(key, '[redacted]')[:200]
            if error.code in (429, 500, 502, 503, 504) and attempt < len(HTTP_BACKOFF) - 1:
                delay = HTTP_BACKOFF[attempt]
                print(json.dumps(dict(event='gemini_retry', http_status=error.code, attempt=attempt + 1,
                                       sleep_s=delay, detail=detail)), flush=True)
                time.sleep(delay)
                continue
            raise RuntimeError(f'Gemini HTTP {error.code}: {detail}')
        except Exception as error:
            if attempt < len(HTTP_BACKOFF) - 1:
                delay = HTTP_BACKOFF[attempt]
                print(json.dumps(dict(event='transport_error', error=str(error)[:200], attempt=attempt + 1,
                                       sleep_s=delay)), flush=True)
                time.sleep(delay)
                continue
            # Transient exhaustion (503 high-demand storms): return None so the
            # caller skips this community and moves on instead of crashing the
            # whole run. Restarting the script retries the skipped community
            # (existing reports are skipped), so nothing is lost.
            print(json.dumps(dict(event='transient_exhausted', detail=str(error)[:200])), flush=True)
            return None


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/cache/microsoft_graphrag')
    parser.add_argument('--gemini-key-file', type=Path, help='Private key file from secure input; never saved in results')
    args = parser.parse_args()
    out = args.output
    os.environ['TIKTOKEN_CACHE_DIR'] = str(out / 'tokenizer_cache')
    import pandas as pd
    from graphrag.prompts.index.community_report import COMMUNITY_REPORT_PROMPT
    from graphrag.index.operations.summarize_communities.community_reports_extractor import CommunityReportResponse
    from graphrag.index.operations.summarize_communities.graph_context.sort_context import sort_context
    from graphrag.tokenizer.get_tokenizer import get_tokenizer
    key = args.gemini_key_file.read_text().strip() if args.gemini_key_file else os.environ.get('GEMINI_API_KEY')
    if not key:
        raise SystemExit('Missing Gemini key; supply --gemini-key-file or GEMINI_API_KEY')
    tokenizer = get_tokenizer()
    entities = pd.read_parquet(out / 'entities.parquet')
    relationships = pd.read_parquet(out / 'relationships.parquet')
    groups = json.loads((out / 'communities.json').read_text())['groups']
    directory = out / 'reports'
    directory.mkdir(exist_ok=True)
    completed = failed = 0
    failures = []
    for i, group in enumerate(groups):
        path = directory / f"{group['id']}.json"
        if path.exists():
            continue
        cid = group['id']
        members = set(group['nodes'])
        selected = entities[entities.title.isin(members)].sort_values('degree', ascending=False)
        rels = relationships[relationships.source.isin(members) & relationships.target.isin(members)].sort_values('rank', ascending=False)
        edges = rels[['human_readable_id', 'source', 'target', 'description', 'rank']].rename(columns={'rank': 'combined_degree'}).to_dict('records')
        local_context = [dict(title=r.title, node_details=dict(human_readable_id=r.human_readable_id, title=r.title, description=r.description),
                              edge_details=edges if j == 0 else []) for j, r in enumerate(selected.itertuples())]
        context_budget = CONTEXT_TOKENS
        truncated_context = False
        source = sort_context(local_context, tokenizer, max_context_tokens=context_budget)
        prompt = COMMUNITY_REPORT_PROMPT.format(input_text=source, max_report_length=600)
        if tokenizer.num_tokens(prompt) > MAX_INPUT_TOKENS:
            context_budget = FALLBACK_CONTEXT_TOKENS
            truncated_context = True
            source = sort_context(local_context, tokenizer, max_context_tokens=context_budget)
            prompt = COMMUNITY_REPORT_PROMPT.format(input_text=source, max_report_length=FALLBACK_REPORT_WORDS)
            print(json.dumps(dict(event='context_fallback', community=cid, budget=context_budget,
                                  needed_input_tokens=tokenizer.num_tokens(prompt))), flush=True)
        ok = False
        for gen_attempt in range(GEN_ATTEMPTS):
            started = time.perf_counter()
            result = gemini_chat(key, prompt)
            if result is None:
                print(json.dumps(dict(event='report_failed_transient', community=cid, attempt=gen_attempt + 1)), flush=True)
                continue
            choice = result['choices'][0]
            content = choice['message']['content']
            if str(choice.get('finish_reason', '')).upper() == 'MAX_TOKENS':
                print(json.dumps(dict(event='truncated_report', community=cid, attempt=gen_attempt + 1,
                                      usage=result.get('usage'))), flush=True)
                continue
            try:
                report = CommunityReportResponse.model_validate_json(content).model_dump()
            except Exception as error:
                print(json.dumps(dict(event='invalid_report_json', community=cid, attempt=gen_attempt + 1,
                                       detail=str(error)[:200])), flush=True)
                continue
            mentioned = [name for name in members if name.casefold() in json.dumps(report, ensure_ascii=False).casefold()]
            if not mentioned or 'Verdant Oasis Plaza' in json.dumps(report):
                print(json.dumps(dict(event='ungrounded_report', community=cid, attempt=gen_attempt + 1,
                                       example_copy='Verdant Oasis Plaza' in json.dumps(report))), flush=True)
                continue
            path.write_text(json.dumps(dict(report=report, model=MODEL, seconds=time.perf_counter() - started,
                source_sha256=hashlib.sha256(source.encode()).hexdigest(), input_tokens=tokenizer.num_tokens(source),
                mentioned_members=mentioned, usage=result.get('usage', {}),
                **({'context_truncated': True, 'context_budget': context_budget} if truncated_context else {})),
                indent=2), encoding='utf8')
            completed += 1
            ok = True
            print(json.dumps(dict(event='report_gemini', community=cid, completed=completed, total=len(groups),
                seconds=round(time.perf_counter() - started, 2), input_tokens=tokenizer.num_tokens(source),
                usage=result.get('usage'), mentioned=len(mentioned))), flush=True)
            break
        if not ok:
            failed += 1
            failures.append(cid)
            print(json.dumps(dict(event='report_failed', community=cid)), flush=True)
        if (i + 1) % 10 == 0:
            print(json.dumps(dict(event='progress', processed=i + 1, total=len(groups), completed=completed,
                                  failed=failed, remaining=len(groups) - i - 1)), flush=True)
    print(json.dumps(dict(event='done', completed=completed, failed=failed, failures=failures,
                         reports_present=sum(1 for _ in directory.glob('*.json')))), flush=True)


if __name__ == '__main__':
    main()
