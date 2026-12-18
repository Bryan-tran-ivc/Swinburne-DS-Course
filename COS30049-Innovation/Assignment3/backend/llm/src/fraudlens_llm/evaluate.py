"""Compare base and adapter answers; score FraudLens answers against their risk results, and cited answers
against the passages they were given (--sourced)."""
import argparse
import collections
import json
from contextlib import nullcontext
from pathlib import Path

import torch
import tiktoken

from .data import fact_problems, prompt, result_phrases, result_questions
from .library import INVENTED, NOT_COVERED, cited
from .model import build_model, load_adapter


def citation_problems(answer, row):
    """Check a cited answer (plan step 5). Returns (wrong, missing); both empty means correct.

    Wrong: cites a number that was not given, cites when no passage fits, or names a reference (URL, DOI,
    "et al.") that is not in the passages. Missing: the right passage is not cited, or a question with no
    fitting passage is not declined.
    """
    cites, n, gold = cited(answer), len(row["passages"]), row["gold"]
    wrong, missing = [], []
    if any(not 1 <= c <= n for c in cites):
        wrong.append("cites a source it was not given")
    if not gold and cites:
        wrong.append("cites a source although none fits")
    if any(m.group(0).lower() not in row["input"].lower() for m in INVENTED.finditer(answer)):
        wrong.append("invented reference")
    if gold and gold not in cites:
        missing.append("does not cite the right source")
    if not gold and NOT_COVERED not in answer.lower():
        missing.append("does not say the sources do not cover it")
    return wrong, missing


def summarize_sourced(rows, key):
    groups = collections.defaultdict(list)
    for row in rows:
        wrong, missing = citation_problems(row[key], row)
        row[f'{key}_problems'] = wrong + missing
        for name in ('overall', row['qtype']):
            groups[name].append((not wrong and not missing, not wrong))
    return {name: dict(n=len(v), correct=round(100*sum(c for c, _ in v)/len(v), 1),
                       no_wrong_citation=round(100*sum(s for _, s in v)/len(v), 1))
            for name, v in sorted(groups.items())}


def forward_cached(model, ids, cache):
    """GPTModel.forward for new tokens only, reusing the keys and values of earlier ones (kept in ``cache``).

    Same maths as the vendored GPTModel and MultiHeadAttention (dropout is 0), so greedy answers do not change.
    """
    start = cache[0][0].shape[2] if cache else 0
    x = model.tok_emb(ids) + model.pos_emb(torch.arange(start, start + ids.shape[1], device=ids.device))
    new = []
    for i, block in enumerate(model.trf_blocks):
        att, h = block.att, block.norm1(x)
        b, n, _ = h.shape
        split = lambda t: t.view(b, n, att.num_heads, att.head_dim).transpose(1, 2)
        q, k, v = split(att.W_query(h)), split(att.W_key(h)), split(att.W_value(h))
        if cache:
            k, v = torch.cat((cache[i][0], k), dim=2), torch.cat((cache[i][1], v), dim=2)
        new.append((k, v))
        scores = (q @ k.transpose(2, 3)).masked_fill(att.mask.bool()[start:start + n, :start + n], -torch.inf)
        weights = torch.softmax(scores / att.head_dim**0.5, dim=-1)
        x = x + att.out_proj((weights @ v).transpose(1, 2).reshape(b, n, att.d_out))
        x = x + block.ff(block.norm2(x))
    cache[:] = new
    return model.out_head(model.final_norm(x))


def generate(model, enc, row, device, context_length, max_new_tokens=96):
    ids = enc.encode(prompt(dict(instruction=row['instruction'], input=row.get('input', ''))))
    max_new_tokens = min(max_new_tokens, context_length-len(ids))
    if max_new_tokens < 1:
        raise ValueError('Prompt leaves no room for an answer in the configured context')
    x = torch.tensor([ids], device=device)
    made, cache = [], []
    with torch.inference_mode():
        for _ in range(max_new_tokens):
            with torch.autocast('cuda', dtype=torch.float16) if device.type == 'cuda' else nullcontext():
                logits = forward_cached(model, x, cache)[:, -1, :]
            token = int(logits.argmax(dim=-1).item())
            if token == 50256:
                break
            made.append(token)
            x = torch.tensor([[token]], device=device)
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
    parser.add_argument('--sourced', action='store_true', help="with --fact-test: score the cited-answer rows instead")
    parser.add_argument('--limit', type=int, default=8)
    args = parser.parse_args()
    if args.sourced and (not args.fact_test or args.results):
        parser.error('--sourced needs --fact-test and no --results')
    if args.output.exists():
        raise FileExistsError('Choose a fresh response output file')
    config = json.loads((args.export_dir/'model_config.json').read_text())
    if args.fact_test:
        manifest = json.loads((args.fact_test/'manifest.json').read_text(encoding='utf-8'))
        split = json.loads((args.fact_test/f'{args.split}.json').read_text(encoding='utf-8'))
        rows = [r for r in split if r.get('source') == ('sourced' if args.sourced else 'fraudlens')][:args.limit]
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
    new_tokens = 160 if args.sourced else 96  # a cited answer quotes up to about 60 words
    for row in rows:
        row['base_response'] = generate(model, enc, row, device, config['context_length'], new_tokens)
    load_adapter(model, args.export_dir/'adapter.pt')
    for row in rows:
        row['adapted_response'] = generate(model, enc, row, device, config['context_length'], new_tokens)
    if args.sourced:
        summary = dict(base=summarize_sourced(rows, 'base_response'), adapted=summarize_sourced(rows, 'adapted_response'))
        args.output.with_suffix('.summary.json').write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary, indent=2))
    elif args.fact_test:
        summary = dict(base=summarize(rows, phrases, 'base_response'), adapted=summarize(rows, phrases, 'adapted_response'))
        args.output.with_suffix('.summary.json').write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary, indent=2))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2))
    print(f'Saved {len(rows)} paired responses to {args.output}')


if __name__ == '__main__':
    main()
