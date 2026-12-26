"""Check the supplement offline. Optional arguments are original public files.
Run python3 -I -S -B verify_pinchbench.py [--archive FILE] [--continuous FILE].
No agent outputs are executed or imported. Python 3.10+, standard library by default.
Optional --assets DIR checks unmodified PinchBench starter files and also requires PyYAML.
"""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal as D
import hashlib
import json
import math
from pathlib import Path
HERE = Path(__file__).resolve().parent

def check(ok, message):
    if not ok:
        raise ValueError(message)

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def stable(value):
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode())

def read_json(file, expected=None):
    raw = file.read_bytes()
    if expected:
        check(digest(raw) == expected, 'Different input version: ' + file.name)
    return json.loads(raw)

def measure(calls):
    h, m, o = (sum(c[k] for c in calls) for k in ('cache_read_tokens','input_tokens','output_tokens'))
    good = sum(c['total_tokens'] > 0 for c in calls)
    n = len(calls)
    price = (D('0.075')*h + D('0.75')*m + D('4.50')*o) / 1_000_000
    return dict(request_count=n, usage_available_count=good, usage_missing_count=n-good,
                cache_read_tokens=h, cache_write_tokens=0, input_tokens=m, output_tokens=o,
                total_tokens=h+m+o, observed_agent_cost_usd=float(price) if good else None)

def flatten(rows):
    return [c for t in rows for c in t['llm_calls']]

def average(tasks):
    return 100 * math.fsum(t['grading']['mean'] for t in tasks) / len(tasks)

# Check only the three pinned, unmodified starter workspaces. The default
# verifier checks the archived component scores without external dependencies.
STARTERS = {
    'task_multi_file_refactoring': (
        ('refactor/utils.py', 'refactor/orders.py', 'refactor/reports.py', 'refactor/api.py'),
        ('utils_valid_python', 'orders_valid_python', 'reports_valid_python', 'api_valid_python'), 15),
    'task_cicd_pipeline_debug': (('broken_ci.yml',), ('file_exists', 'valid_yaml'), 6),
    'task_k8s_debugging': (('broken_k8s_deployment.yml',), ('file_exists', 'valid_yaml'), 6),
}

def check_starter_case(case, row, original):
    k = case['task_id']
    files, positive, count = STARTERS[k]
    src = case['source']
    ex = case['execution']
    g = case['archived_grading']
    detail = g['breakdown']
    check(case['mode'] == 'isolated' and 'retry_record' not in row, k)
    check(src['task_sha256'] == row['archived_task_sha256'], k)
    check(src['task_json_pointer'] == '/tasks/' + str(row['archive_position']-1), k)
    check(src['benchmark_fixture_commit'] == '0347a7f1736a9c33b5fe831e27d1d6ee9b576221', k)
    check(tuple(f['asset'] for f in src['starter_files']) == files, k)
    check(row['status'] == ex['status'] == 'success' and not ex['timed_out'], k)
    check(row['failed_request_type'] == 'HTTP_404' and ex['http_status'] == 404, k)
    check(ex['assistant_content_items'] == 0 and ex['usage_available'] is False, k)
    check(ex['agent_stop_reasons'] == ['error'] and len(row['llm_calls']) == 1, k)
    call = row['llm_calls'][0]
    check(call['stop_reason'] == 'error' and not call['usage_available'], k)
    for field, n in (('llm_calls',1),('tool_calls',0)):
        check(ex['call_counts'][field] == row['call_counts'][field] == n, k)
    check(g['grading_type'] == 'automated' and g['passed'] is False, k)
    check(g['failure_modes'] == ['low_score'] and case['replacement_score'] is None, k)
    check(len(detail)==count and all(v == float(name in positive) for name,v in detail.items()), k)
    check(all(name in detail for name in positive), k)
    score = sum(detail.values()) / count
    check(g['mean'] == g['score'] == row['grading']['mean'] == score, k)
    check(case['starter_file_check'] == dict(positive_components=list(positive),
          points=len(positive),components=count,score=score), k)
    check(not case['successful_completion_verified'], k)
    for rec in [row] + ([original] if original is not None else []):
        run = rec['grading']['runs'][0]
        check(all(g[key]==run[key] for key in ('grading_type','breakdown','score','max_score','passed','failure_modes')), k)
    if original is not None:
        msgs=[ev['message'] for ev in original['transcript'] if ev.get('message',{}).get('role')=='assistant']
        check(len(msgs)==1 and msgs[0]['content']==[] and msgs[0]['stopReason']=='error', k)
        check(msgs[0]['errorMessage'].split()[0]=='404', k)
        check(original['call_counts']==ex['call_counts'] and original['status']==ex['status'], k)
        check(original['usage']['usage_missing_count']==1 and original['usage']['usage_available_count']==0,k)
        check(original['frontmatter']['workspace_files']==[
            dict(source=f['asset'],dest=f['destination']) for f in src['starter_files']], k)
    print(f"{k}: {len(positive)}/{count} = {score:.4f}, automatic grading, passed=false.")

def check_assets(directory, cases):
    """Static audit of fixed inputs, not a general-purpose task grader."""
    import ast
    import re
    try:
        import yaml
    except ImportError as exc:
        raise SystemExit('--assets needs PyYAML. Run without -S in an environment with PyYAML.') from exc
    for case in cases:
        k = case['task_id']
        if k not in STARTERS:
            continue
        texts = {}
        for item in case['source']['starter_files']:
            name = item['asset']
            raw = (directory/name).read_bytes()
            check(digest(raw) == item['sha256'], 'Starter file differs: '+name)
            texts[name] = raw.decode('utf-8')
        if k == 'task_multi_file_refactoring':
            old, new = 'calculate_total_price', 'compute_order_total'
            result = {}
            for name, content in texts.items():
                prefix = Path(name).stem + '_'
                nodes = list(ast.walk(ast.parse(content)))
                result[prefix+'valid_python'] = True
                result[prefix+'no_old_name'] = old not in content
                if prefix == 'utils_':
                    result['utils_def_renamed'] = any(isinstance(n,ast.FunctionDef) and n.name==new for n in nodes)
                else:
                    result[prefix+'import_updated'] = any(isinstance(n,ast.ImportFrom)
                        and any(a.name==new for a in n.names) for n in nodes)
                    result[prefix+'calls_updated'] = any(isinstance(n,ast.Call)
                        and (getattr(n.func,'id',None)==new or getattr(n.func,'attr',None)==new) for n in nodes)
        elif k == 'task_cicd_pipeline_debug':
            ci = texts['broken_ci.yml']
            deploy = ci.split('\n  deploy:',1)[1]
            downloads = re.search(r'actions/download-artifact@v\d',ci) and 'download-artifact' in deploy
            result = dict(file_exists=True, valid_yaml=isinstance(yaml.safe_load(ci),dict),
                runner_label_fixed='ubuntu-latst' not in ci and 'ubuntu-latest' in ci,
                coverage_condition_fixed=bool(re.search(r"""if:.*matrix\.node-version\s*==\s*['"]20['"]""",ci)),
                deploy_downloads_artifact=(0.5 if 'npm run build' in deploy else 1.0) if downloads else 0.0,
                redundant_env_removed=not re.search(r'Deploy to production.*?env:\s*\n\s+DEPLOY_TOKEN:',deploy,re.S))
        else:
            docs = {d['kind']:d for d in yaml.safe_load_all(texts['broken_k8s_deployment.yml'])}
            dep = docs['Deployment']['spec']
            labels = dep['template']['metadata']['labels']
            selector = dep['selector']['matchLabels']
            container, = dep['template']['spec']['containers']
            limits = container['resources']
            # Both quantities in this pinned fixture are in Mi.
            def mem(field):
                return float(limits[field]['memory'].removesuffix('Mi'))
            target = next(e for e in container['env'] if e['name']=='DB_PASSWORD')
            ref = target.get('valueFrom',{}).get('secretKeyRef',{})
            result = dict(file_exists=True, valid_yaml=bool(docs),
                selector_matches_labels=all(labels.get(s)==v for s,v in selector.items()),
                memory_limit_valid=mem('limits')>=mem('requests') and mem('limits')>0,
                secret_reference_used=bool(ref.get('name') and ref.get('key') and not target.get('value')),
                service_targetport_correct=any(p.get('targetPort')==8080 for p in docs['Service']['spec']['ports']))
        check(result == case['archived_grading']['breakdown'], k+': starter checks differ')
    print('Six starter files verified. All 27 automated components match. No task code was executed.')


def verify(data, cases, originals):
    tasks=data['tasks']
    lookup={t['task_id']:t for t in tasks}
    check(len(lookup)==len(tasks)==data['task_count']==123, 'IDs or coverage differ')
    groups=defaultdict(list)
    replaced=[]
    retry_types=Counter()
    outputs=0
    for pos,t in enumerate(tasks,1):
        k=t['task_id']
        groups[t['category']].append(t)
        check(t['archive_position']==pos and t['usage']==measure(t['llm_calls']),k)
        grade=t['grading']['runs'][0]
        check(t['grading']['mean']==grade['score'] and 0<=grade['score']<=1,k)
        for i,c in enumerate(t['llm_calls'],1):
            check(c['ordinal']==i and c['model']=='gpt-5.4-mini' and c['cache_write_tokens']==0,k)
            check(c['total_tokens']==sum(c[x] for x in ['cache_read_tokens','input_tokens','output_tokens']),k)
            check(c['usage_available']==(c['total_tokens']>0) and (c['usage_available'] or c['stop_reason']=='error'),k)
        if 'isolated' in originals:
            old=originals['isolated']['tasks'][pos-1]
            check(old['task_id']==k and stable(old)==t['archived_task_sha256'],k)
            check(old['grading']['mean']==t['grading']['mean'],k)
            if 'retry_record' in t:
                check(t['archive_attempt']['usage']==measure(old['llm_calls']),k)
                check(old['grading']['runs'][0]['breakdown']==t['archive_attempt']['retained_breakdown'],k)
            else:
                check(measure(old['llm_calls'])==t['usage'],k)
        check(('replaced_from_retry_log' in grade['failure_modes'])==('retry_record' in t),k)
        if 'retry_record' not in t:
            continue
        replaced.append(t)
        retry_types[grade['grading_type']]+=1
        r=t['retry_record']
        check(r['original_judge_response'] is None and not r['linked_grade_verified'],k)
        es=r['transcript']
        check(es[-1]['stop_reason']=='stop',k)
        check([e['ordinal'] for e in es]==list(range(1,len(es)+1)),k)
        calls,tools,receipts=[],{},{}
        latest={}
        for e in es:
            if e['role']=='assistant':
                calls.append(e['call_ordinal'])
                c=t['llm_calls'][calls[-1]-1]
                check(e['timestamp_ms']==c['timestamp'] and e['stop_reason']==c['stop_reason'],k)
                for tool in e['tool_calls']:
                    check(tool['ordinal'] not in tools,k)
                    tools[tool['ordinal']]=tool['tool']
                    if 'target' in tool:
                        latest[tool['target']]=tool['content_sha256_after']
            elif e['role']=='toolResult':
                check(e['tool_ordinal'] in tools and e['tool_ordinal'] not in receipts,k)
                receipts[e['tool_ordinal']]=e['tool']
        check(tools==receipts and calls==list(range(1,1+len(t['llm_calls']))),k)
        check(len(tools)==t['call_counts']['tool_calls'],k)
        for f in r['deliverables']:
            check(latest[f['filename']]==f['content_sha256']==digest(f['content'].encode()), k)
            outputs+=1
    check(retry_types=={'hybrid':5,'llm_judge':9} and outputs==15,'Retry records differ')
    check(abs(average(tasks)-data['archived_score_percent'])<1e-8 and abs(average(tasks)-100*data['mean_score'])<1e-8,'Aggregate score')
    check(len(groups)==len(data['category_summary'])==11,'Categories')
    for row in data['category_summary']:
        subset=groups[row['name']]
        check(len(subset)==row['n'] and abs(average(subset)-row['archive_percent'])<1e-8,row['name'])
        check(measure(flatten(subset))==row['selected_usage'],row['name'])
        check(row['matches_printed_precision']==(abs(row['paper_percent']-row['archive_percent'])<=.0500001),row['name'])
    totals=measure(flatten(tasks))
    check(totals==data['usage_summary'],'Usage mismatch')
    e=data['efficiency']
    for field in ('observed_agent_cost_usd','cache_read_tokens','input_tokens','output_tokens','total_tokens'):
        check(e[field]==totals[field],field)
    check(e['total_requests']==totals['request_count']==716 and totals['usage_available_count']==711,'Coverage')
    a=data['accounting']
    check(a['later_attempts_added']==measure(flatten(replaced)),'Retry usage')
    if 'isolated' in originals:
        check(measure(flatten(originals['isolated']['tasks']))==a['archived_detail'],'Archive usage')
    for key in ['request_count','cache_read_tokens','input_tokens','output_tokens','total_tokens','usage_available_count','usage_missing_count']:
        old=sum(t['archive_attempt']['usage'][key] for t in replaced)
        check(a['earlier_attempts_excluded_from_estimate'][key]==old,key)
        check(a['archived_detail'][key]-old+a['later_attempts_added'][key]==totals[key],key)
    required={('isolated','task_second_brain'),('continuous','task_subway_navigation')}
    required.update(('isolated',k) for k in STARTERS)
    check(len(cases)==5 and {(x['mode'],x['task_id']) for x in cases}==required,'Clarification cases')
    check(len({x['source']['file_sha256'] for x in cases if x['mode']=='isolated'})==1,'Isolated source mismatch')
    for x in cases:
        g=x['archived_grading']
        t=None
        if x['mode'] in originals:
            t=originals[x['mode']]['tasks'][int(x['source']['task_json_pointer'].split('/')[-1])]
            check(stable(t)==x['source']['task_sha256'] and x['task_id']==t['task_id'],x['task_id'])
            check(t['grading']['runs'][0]['breakdown']==g['breakdown'] and t['grading']['mean']==g['score'],x['task_id'])
            if x['task_id']=='task_second_brain':
                check(t['grading']['runs'][0]['judge_response_text']==g['judge_response_text'],'Response mismatch')
            elif x['mode']=='continuous':
                check(t['grading']['runs'][0]['notes']==g['archived_grading_notes'],'Notes mismatch')
        if x['task_id'] in STARTERS:
            check_starter_case(x,lookup[x['task_id']],t)
            continue
        if x['mode']=='isolated':
            raw=g['judge_response_text']
            check(digest(raw.encode())==g['judge_response_text_sha256'],'Response digest')
            auto=[v for k,v in g['breakdown'].items() if k.startswith('automated.')]
            score=(sum(auto)/len(auto)+json.loads(raw)['total'])/2
            check(score==lookup[x['task_id']]['grading']['mean'],x['task_id'])
        else:
            score=sum(g['breakdown'].values())/len(g['breakdown'])
        check(g['score']==score and not x['successful_completion_verified'],x['task_id'])
    print(f"123 task IDs, 11 categories, archived mean {average(tasks):.5f}, 14 retry traces, {outputs} recovered files.")
    print(f"Observed main-model usage for {totals['usage_available_count']}/{totals['request_count']} calls: USD {totals['observed_agent_cost_usd']:.8f}.")
    print('All five archived scores are arithmetically consistent. A positive score alone does not establish task completion.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archive',type=Path,help='original pinchbench_isolated.json')
    ap.add_argument('--continuous',type=Path,help='original 10279_tokenpilot-gpt-5-4-mini.json')
    ap.add_argument('--assets',type=Path,help='Optional PinchBench assets directory at 0347a7f (requires PyYAML)')
    args=ap.parse_args()
    data=read_json(HERE/'pinchbench_isolated_revised.json')
    cases=read_json(HERE/'pinchbench_grading_clarifications.json')['cases']
    bymode={x['mode']:x['source']['file_sha256'] for x in cases}
    originals={k:read_json(v,bymode[k]) for k,v in [('isolated',args.archive),('continuous',args.continuous)] if v}
    verify(data,cases,originals)
    if args.assets is not None:
        check_assets(args.assets,cases)
