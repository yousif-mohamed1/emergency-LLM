"""Assemble this Graphify run with coverage and source-evidence checks."""
import json
import re
import sys
from pathlib import Path

from graphify.build import build_from_json
from graphify.cache import drop_unreported_chunk_sources, save_semantic_cache
from graphify.cluster import cluster, score_all
from graphify.analyze import god_nodes, surprising_connections, suggest_questions
from graphify.diagnostics import diagnose_extraction, format_diagnostic_report
from graphify.export import to_json
from graphify.report import generate

ROOT = Path.cwd()
OUT = ROOT / 'graphify-out'
SPEC = Path(r'C:\Users\sushi\.codex\skills\graphify\references\extraction-spec.md')

def read(name):
    return json.loads((OUT / name).read_text(encoding='utf-8'))

def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def text_file(path):
    data = Path(path).read_bytes()
    return data.decode('utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')

def assemble():
    chunks = []
    coverage = {}
    for i in range(1, 4):
        chunk = read(f'.graphify_chunk_{i:02d}.json')
        assert isinstance(chunk.get('nodes'), list) and isinstance(chunk.get('edges'), list)
        assert isinstance(chunk.get('hyperedges', []), list)
        for path in read(f'chunk_{i:02d}_files.json'):
            actual = len(text_file(path).splitlines())
            reported = chunk.get('coverage', {}).get(path, 0)
            assert reported >= actual, (path, reported, actual)
            coverage[path] = {'lines_read': reported, 'total_lines': actual}
        chunks.append(chunk)
    unread, dropped = drop_unreported_chunk_sources(OUT, ROOT)
    assert not unread and not dropped, (unread, dropped)
    write('coverage.json', coverage)
    (OUT / '.graphify_partial.txt').write_text('', encoding='utf-8')
    new = {key: [x for c in chunks for x in c.get(key, [])] for key in ('nodes', 'edges', 'hyperedges')}
    new.update(input_tokens=0, output_tokens=0)
    uncached = (OUT / '.graphify_uncached.txt').read_text(encoding='utf-8').splitlines()
    saved = save_semantic_cache(new['nodes'], new['edges'], new['hyperedges'], root=str(ROOT), allowed_source_files=uncached, prompt_file=str(SPEC), partial_source_files=[])
    print('Complete coverage:', len(coverage), 'files; cached:', saved)
    cached = read('.graphify_cached.json')
    sem = {key: cached.get(key, []) + new.get(key, []) for key in ('nodes', 'edges', 'hyperedges')}
    sem['nodes'] = list({n['id']: n for n in sem['nodes']}.values())
    for key in ('nodes', 'edges'):
        for item in sem[key]:
            item['_origin'] = 'semantic'
    ast = read('.graphify_ast.json')
    nodes = {n['id']: n for n in ast['nodes']}
    for node in sem['nodes']:
        nodes.setdefault(node['id'], node)
    result = dict(nodes=list(nodes.values()), edges=ast['edges'] + sem['edges'], hyperedges=sem['hyperedges'], input_tokens=0, output_tokens=0)
    # Explicit full-path mentions connect documentation to code without guessing.
    file_nodes = {}
    for node in ast['nodes']:
        src = node.get('source_file', '').replace('\\', '/')
        if not src:
            continue
        expected = re.sub(r'[^\w]', '_', str(Path(src).with_suffix('')).casefold())
        if node['id'] == expected:
            file_nodes[src] = node['id']
    for path in uncached:
        rel = Path(path).relative_to(ROOT).as_posix()
        stem = re.sub(r'[^\w]', '_', str(Path(rel).with_suffix('')).casefold())
        doc_id = stem + '_source_document'
        nodes_for_doc = [n for n in sem['nodes'] if n.get('source_file') == path]
        if not nodes_for_doc:
            continue
        result['nodes'].append(dict(id=doc_id, label=rel, file_type='document', source_file=path, source_location='L1', _origin='semantic'))
        for node in nodes_for_doc:
            result['edges'].append(dict(source=doc_id, target=node['id'], relation='contains', confidence='EXTRACTED', confidence_score=1.0, source_file=path, source_location=node.get('source_location'), weight=1.0, _origin='semantic'))
        for number, line in enumerate(text_file(path).splitlines(), 1):
            for src, target in file_nodes.items():
                if src in line:
                    result['edges'].append(dict(source=doc_id, target=target, relation='references', confidence='EXTRACTED', confidence_score=1.0, source_file=path, source_location=f'L{number}', weight=1.0, _origin='semantic'))
    # Preserve the actual named policy entries, which generic YAML AST keys merge.
    import yaml
    rules_text = text_file(ROOT / 'config/rules.yaml')
    rule_config = yaml.safe_load(rules_text)
    for rule in rule_config['rules']:
        rule_id = 'config_rules_' + rule['id'].lower().replace('-', '_')
        line = next(i for i, value in enumerate(rules_text.splitlines(), 1) if 'id: ' + rule['id'] in value)
        result['nodes'].append(dict(id=rule_id, label=rule['id'] + ' ' + rule['service'] + ' ' + rule['level'], file_type='code', source_file='config/rules.yaml', source_location=f'L{line}', rationale=rule['description'], policy_status='draft', conditions=rule['when'], _origin='ast'))
        result['edges'].append(dict(source='config_rules', target=rule_id, relation='contains', confidence='EXTRACTED', confidence_score=1.0, source_file='config/rules.yaml', source_location=f'L{line}', weight=1.0, _origin='ast'))
        for path in uncached:
            matches = [i for i, value in enumerate(text_file(path).splitlines(), 1) if re.search(r'(?<![\w-])' + re.escape(rule['id']) + r'(?![\w-])', value)]
            if matches:
                doc_stem = re.sub(r'[^\w]', '_', str(Path(Path(path).relative_to(ROOT).as_posix()).with_suffix('')).casefold())
                result['edges'].append(dict(source=doc_stem + '_source_document', target=rule_id, relation='references', confidence='EXTRACTED', confidence_score=1.0, source_file=path, source_location=f'L{matches[0]}', weight=1.0, _origin='semantic'))
    workbook_docs = [n for n in result['nodes'] if n['id'].endswith('_source_document') and '/converted/Final V_1_' in n.get('source_file','').replace('\\','/')]
    if workbook_docs:
        workbook_id = workbook_docs[0]['id']
        result['edges'].append(dict(source='config_rules', target=workbook_id, relation='references', confidence='EXTRACTED', confidence_score=1.0, source_file='config/rules.yaml', source_location='L8', weight=1.0, _origin='ast'))
    # Materialize only external stubs that Graphify itself derives from imports.
    provisional = build_from_json(result, root=str(ROOT), directed=False)
    declared = {n['id'] for n in result['nodes']}
    for node_id, attributes in provisional.nodes(data=True):
        if node_id not in declared and attributes.get('external'):
            result['nodes'].append(dict(id=node_id, **attributes))
    write('.graphify_extract.json', result)
    write('extraction-audit.json', result)
    graph = build_from_json(result, root=str(ROOT), directed=False)
    assert graph.number_of_nodes()
    communities = cluster(graph)
    cohesion = score_all(graph, communities)
    assert to_json(graph, communities, str(OUT / 'graph.json'), force=False)
    analysis = dict(communities=communities, cohesion=cohesion, gods=god_nodes(graph), surprises=surprising_connections(graph, communities))
    write('.graphify_analysis.json', analysis)
    health = diagnose_extraction(result, directed=False, root=str(ROOT))
    write('graph-health.json', health)
    print(format_diagnostic_report(health))
    for cid, members in communities.items():
        top = sorted(members, key=lambda n: graph.degree(n), reverse=True)
        print('COMMUNITY', cid, len(members), [(graph.nodes[n].get('label'), graph.nodes[n].get('source_file')) for n in top[:10]])

def finish():
    from datetime import datetime, timezone
    from graphify.detect import save_manifest
    from graphify.cli import _stamped_manifest_files
    extraction = read('.graphify_extract.json')
    detection = read('.graphify_detect.json')
    analysis = read('.graphify_analysis.json')
    labels = {int(k): v for k, v in read('.graphify_labels.json').items()}
    communities = {int(k): v for k, v in analysis['communities'].items()}
    cohesion = {int(k): v for k, v in analysis['cohesion'].items()}
    graph = build_from_json(extraction, root=str(ROOT), directed=False)
    questions = suggest_questions(graph, communities, labels)
    report = generate(graph, communities, cohesion, labels, analysis['gods'], analysis['surprises'], detection, {'input': 0, 'output': 0}, str(ROOT), suggested_questions=questions)
    report += '\n## Build audit\n\nSemantic token usage and monetary cost are unavailable from the session agent tools; zero values in the generated cost section are placeholders, not measured usage or a claim of free extraction. No separate model API was used.\n\nAll 26 semantic files were read completely. The two UTF-16 logs were checked using their actual encoding. Workbook coverage uses the converted Markdown sidecar. See coverage.json and graph-health.json.\n\nThe default undirected graph merges relationships between the same pair of nodes. Full relationship evidence is retained in extraction-audit.json. Historical results and draft dispatch policies are documentation, not clinical validation.\n'
    health = read('graph-health.json')
    report += f"\nGraph health: {health['dangling_endpoint_edges']} dangling endpoints; {health['self_loop_edges']} self-loop (recursive novelty traversal); {health['undirected_same_endpoint_collapsed_edges']} same-endpoint relationships merged in the default undirected view. The raw audit preserves them.\n\nRaw JSONL traces, CSV/TSV copies, ZIP snapshots, CSS, launcher batch files, and runtime logs are outside the default extraction; coverage-exclusions.json lists these files. No archive contents were expanded.\n"
    (OUT / 'GRAPH_REPORT.md').write_text(report, encoding='utf-8')
    assert to_json(graph, communities, str(OUT / 'graph.json'), community_labels=labels)
    corpus = detection.get('all_files') or detection['files']
    stamped = _stamped_manifest_files(corpus, extraction, ROOT, partial_source_files=set())
    dispatched = {f for k in ('document','paper','image') for f in detection['files'].get(k, [])}
    stamped_set = {f for files in stamped.values() for f in files}
    save_manifest(stamped, root=str(ROOT), scan_corpus={f for files in corpus.values() for f in files}, clear_semantic=dispatched-stamped_set or None)
    write('cost.json', dict(runs=[dict(date=datetime.now(timezone.utc).isoformat(), input_tokens=None, output_tokens=None, files=detection['total_files'], usage_status='unavailable_from_agent_tool')], total_input_tokens=None, total_output_tokens=None))
    print('Graph:',graph.number_of_nodes(),'nodes,',graph.number_of_edges(),'edges,',len(communities),'communities')
    print('Usage: unavailable from agent tool, not zero')

if __name__ == '__main__':
    assemble() if sys.argv[1] == 'assemble' else finish()
