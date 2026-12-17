"""Write notebooks/showcase.ipynb: base Qwen3.5-4B vs the fine-tuned adapter on real held-out questions, scored by
code. Executed on the lab GPUs (nbclient) so the saved outputs are genuine.

python scripts/make_showcase_notebook.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def md(s):
    return {"cell_type": "markdown", "metadata": {}, "source": s}


def code(s):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s}


cells = [
    md("# Indian Salaried Payroll Copilot: base vs fine-tuned\n\n"
       "Base **Qwen/Qwen3.5-4B** vs the same model with our AutoScientist LoRA adapter, on questions from our "
       "held-out set (a separate seed, never trained on). Each question has a correct answer computed by our "
       "rules engine; the verdicts below come from code (`scripts/score_eval.py`), not an LLM.\n\n"
       "Both models run with thinking off and greedy decoding. Outputs were produced on our GPUs (RTX 6000 Ada)."),
    code("import json, os, sys, time, torch\n"
         "from pathlib import Path\n"
         "from IPython.display import Markdown, display\n"
         "from transformers import AutoModelForImageTextToText, AutoTokenizer\n"
         "from peft import PeftModel\n"
         "REPO = Path(os.environ.get('PAYROLL_REPO', 'repo'))\n"
         "sys.path[:0] = [str(REPO), str(REPO / 'scripts')]\n"
         "from score_eval import headline_ok, HEADLINE_KEYS, tol\n"
         "from payroll_engine.parse import amounts\n"
         "BASE = os.environ.get('BASE_MODEL', 'Qwen/Qwen3.5-4B')\n"
         "ADAPTER = os.environ.get('ADAPTER', 'adapter')\n"
         "HELDOUT = os.environ.get('HELDOUT', 'heldout.jsonl')\n"
         "tok = AutoTokenizer.from_pretrained(BASE, padding_side='left')\n"
         "model = AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.bfloat16).to('cuda').eval()\n"
         "model = PeftModel.from_pretrained(model, ADAPTER).eval()\n"
         "print('loaded', BASE, '+', ADAPTER)"),
    code("def generate(prompts, use_adapter=True, max_new=2048, bs=16):\n"
         "    texts = [tok.apply_chat_template([{'role': 'user', 'content': p}], tokenize=False,\n"
         "                                     add_generation_prompt=True, enable_thinking=False) for p in prompts]\n"
         "    outs = []\n"
         "    for i in range(0, len(texts), bs):\n"
         "        enc = tok(texts[i:i + bs], return_tensors='pt', padding=True, add_special_tokens=False).to('cuda')\n"
         "        with torch.no_grad():\n"
         "            if use_adapter:\n"
         "                o = model.generate(**enc, max_new_tokens=max_new, do_sample=False, pad_token_id=tok.pad_token_id)\n"
         "            else:\n"
         "                with model.disable_adapter():\n"
         "                    o = model.generate(**enc, max_new_tokens=max_new, do_sample=False, pad_token_id=tok.pad_token_id)\n"
         "        outs += [tok.decode(x[enc['input_ids'].shape[1]:], skip_special_tokens=True).strip() for x in o]\n"
         "    return outs\n\n"
         "held = [json.loads(l) for l in open(HELDOUT)]\n"
         "def gold(row):\n"
         "    v = row['meta']['values']; keys = HEADLINE_KEYS.get(row['meta']['family']) or list(v)[:1]\n"
         "    return ', '.join(f'{k} = ₹{v[k]:,}' for k in keys if k in v) or 'see working'\n"
         "def found(row, ans):\n"
         "    # lenient and identical for both models: every key engine figure appears anywhere in the answer (±₹10);\n"
         "    # rows with no non-zero key figure (ask rows, ₹0, dates) fall back to the strict headline check\n"
         "    v = row['meta']['values']; keys = HEADLINE_KEYS.get(row['meta']['family']) or []\n"
         "    vals = [abs(v[k]) for k in keys if v.get(k)]\n"
         "    if not vals:\n"
         "        return headline_ok(row, ans)\n"
         "    got = amounts(ans)\n"
         "    return all(any(abs(x - g) <= tol(x) for g in got) for x in vals)\n"
         "def clip(s, n=1800):\n"
         "    return s if len(s) <= n else s[:n] + '\\n\\n*… (truncated)*'"),
    md("## Showcase: one question per scenario type"),
    code("FAMILIES = ['switch_two_employers', 'switch_form122', 'switch_bonus_near_12L', 'gratuity_addback',\n"
         "            'exit_epf_withdrawal', 'exit_fnf_timelines', 'ask_switch_regime', 'ask_gratuity_contract_type']\n"
         "picks = []\n"
         "for f in FAMILIES:\n"
         "    picks.append(next(r for r in held if r['meta']['family'] == f))\n"
         "hing = next(r for r in held if any(w in r['prompt'].lower().split() for w in ('hai', 'kitna', 'milega', 'kya'))\n"
         "            and r['meta']['family'].startswith(('switch', 'exit', 'gratuity')))\n"
         "picks.append(hing)\n"
         "t0 = time.time()\n"
         "ours = generate([r['prompt'] for r in picks], use_adapter=True)\n"
         "base = generate([r['prompt'] for r in picks], use_adapter=False)\n"
         "print(f'{len(picks)} questions, both models, {time.time() - t0:.0f}s')"),
    code("mark = lambda ok: '✅ correct' if ok else ('❌ wrong' if ok is False else '—')\n"
         "for r, b, o in zip(picks, base, ours):\n"
         "    display(Markdown(f\"---\\n### {r['meta']['family'].replace('_', ' ')}\\n\\n> {r['prompt']}\\n\\n\"\n"
         "                     f\"**Engine's correct answer:** {gold(r)}\\n\\n\"\n"
         "                     f\"**Base Qwen3.5-4B:** {mark(found(r, b))} · \"\n"
         "                     f\"**Fine-tuned:** {mark(found(r, o))}\"))\n"
         "    display(Markdown('#### Base Qwen3.5-4B\\n\\n' + clip(b)))\n"
         "    display(Markdown('#### Fine-tuned\\n\\n' + clip(o, 4000)))"),
    md("## Scored sample: 50 held-out questions\n\nCorrect = every key figure the engine computed appears in the answer "
       "(±₹10), the same lenient rule for both models; ask-don't-guess, ₹0 and date rows use the strict headline check."),
    code("import random\n"
         "sample = random.Random(0).sample(held, 50)\n"
         "o50 = generate([r['prompt'] for r in sample], use_adapter=True)\n"
         "b50 = generate([r['prompt'] for r in sample], use_adapter=False)\n"
         "ok_o = [found(r, a) for r, a in zip(sample, o50)]\n"
         "ok_b = [found(r, a) for r, a in zip(sample, b50)]\n"
         "n = sum(x is not None for x in ok_o)\n"
         "print(f'Final answer correct on {n} scored questions:  base {sum(x is True for x in ok_b)}/{n}  ·  '\n"
         "      f'fine-tuned {sum(x is True for x in ok_o)}/{n}')"),
]
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
(ROOT / "notebooks").mkdir(exist_ok=True)
(ROOT / "notebooks/showcase.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1))
print("wrote notebooks/showcase.ipynb")
