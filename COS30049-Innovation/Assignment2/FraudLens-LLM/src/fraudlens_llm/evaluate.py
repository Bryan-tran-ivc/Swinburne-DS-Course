"""Compare base and adapter answers; score FraudLens answers against their risk results."""
import argparse
import collections
import json
from contextlib import nullcontext
from pathlib import Path

import torch
import tiktoken

from .data import fact_problems, prompt, result_phrases, result_questions
from .model import build_model, load_adapter


def generate(model, enc, row, device, context_length, max_new_tokens=96):
    ids = enc.encode(prompt(dict(instruction=row['instruction'], input=row.get('input', ''))))
    max_new_tokens = min(max_new_tokens, context_length-len(ids))
    if max_new_tokens < 1:
        raise ValueError('Prompt leaves no room for an answer in the configured context')
    x = torch.tensor([ids], device=device)
    made = []
    with torch.inference_mode():
        for _ in range(max_new_tokens):
            with torch.autocast('cuda', dtype=torch.float16) if device.type == 'cuda' else nullcontext():
                logits = model(x)[:, -1, :]
            token = int(logits.argmax(dim=-1).item())
            if token == 50256:
                break
            made.append(token)
            x = torch.cat((x, torch.tensor([[token]], device=device)), dim=1)
            if '\n\n###' in enc.decode(made):
                break
    return enc.decode(made).split('\n\n###')[0].strip()


def summarize(rows, phrases, key):
    """Share of answers that are fully correct and that contain no wrong fact, overall and per type."""
    groups = collections.defaultdict(list)
    for row in rows:
        wrong, missing = fact_problems(row[key], row, phrases[row['facts']['channel']])
        row[f'{key}_problems'] = wrong + missing
        for name in ('overall', row['qtype']):
            groups[name].append((not wrong and not missing, not wrong))
    return {name: dict(n=len(v), correct=round(100*sum(c for c, _ in v)/len(v), 1),
                       no_wrong_fact=round(100*sum(s for _, s in v)/len(v), 1))
            for name, v in sorted(groups.items())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--export-dir', type=Path, required=True)
    parser.add_argument('--prompts', type=Path, default=Path('docs/evaluation_scenarios.json'))
    parser.add_argument('--fact-test', type=Path, help='prepared data folder: score its FraudLens rows')
    parser.add_argument('--split', choices=('dev', 'test'), default='dev', help='use test only once, on the final model')
    parser.add_argument('--results', type=Path, help="exported risk results: score these instead, with --fact-test's question wording")
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--limit', type=int, default=8)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('Choose a fresh response output file')
    config = json.loads((args.export_dir/'model_config.json').read_text())
    if args.fact_test:
        manifest = json.loads((args.fact_test/'manifest.json').read_text(encoding='utf-8'))
        split = json.loads((args.fact_test/f'{args.split}.json').read_text(encoding='utf-8'))
        rows = [r for r in split if r.get('source') == 'fraudlens'][:args.limit]
        phrases = {ch: [x.lower() for x in v] for ch, v in manifest['fraudlens']['factor_phrases'].items()}
        if args.results:
            results = json.loads(args.results.read_text(encoding='utf-8'))
            rows = result_questions(results, split)[:args.limit]
            phrases = {r['facts']['channel']: result_phrases(results) for r in results}
    else:
        rows = json.loads(args.prompts.read_text())[:args.limit]
    device = torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
    model = build_model(config, device=device).eval()
    enc = tiktoken.get_encoding('gpt2')
    for row in rows:
        row['base_response'] = generate(model, enc, row, device, config['context_length'])
    load_adapter(model, args.export_dir/'adapter.pt')
    for row in rows:
        row['adapted_response'] = generate(model, enc, row, device, config['context_length'])
    if args.fact_test:
        summary = dict(base=summarize(rows, phrases, 'base_response'), adapted=summarize(rows, phrases, 'adapted_response'))
        args.output.with_suffix('.summary.json').write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary, indent=2))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2))
    print(f'Saved {len(rows)} paired responses to {args.output}')


if __name__ == '__main__':
    main()
