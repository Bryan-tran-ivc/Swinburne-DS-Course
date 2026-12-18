Upstream: https://github.com/rasbt/LLMs-from-scratch
Pinned commit: fb009538a8875f481a10f3f1f7b93b9ee51a42e3
License: Apache-2.0, reproduced in LICENSE.txt.

Copied without edits:
- pkg/llms_from_scratch/ch03.py
- pkg/llms_from_scratch/ch04.py
- pkg/llms_from_scratch/appendix_e.py

The application imports GPTModel from ch04.py (the same architecture included
in chapter 7's previous_chapters.py) and LinearWithLoRA
from appendix_e.py. The loader in src/fraudlens_llm/model.py adapts the official
ch05/02_alternative_weight_loading/weight-loading-hf-safetensors.ipynb mapping
to stream tensors from a safetensors file. That adaptation is original project
code, not an upstream copy.
