"""GPT-2 XL in the book's GPTModel, with the book's LoRA layer.

Weight names and transposes follow Raschka's chapter 5 safetensors notebook.
This version copies one tensor at a time to limit peak host memory.
"""
import torch
import torch.utils.checkpoint

from vendor.rasbt.ch04 import GPTModel
from vendor.rasbt.appendix_e import LinearWithLoRA


XL = dict(vocab_size=50257, context_length=1024, emb_dim=1600,
          n_heads=25, n_layers=48, drop_rate=0.0, qkv_bias=True)


def _copy(dst, src):
    if dst.shape != src.shape:
        raise ValueError(f"pretrained shape mismatch: {dst.shape} != {src.shape}")
    dst.copy_(src)


def load_pretrained(config, tiny=False, device="cpu"):
    """Load official GPT-2 safetensors into rasbt GPTModel, built directly on ``device``."""
    cfg = dict(XL)
    if tiny:
        cfg.update(vocab_size=128, context_length=64, emb_dim=32,
                   n_heads=4, n_layers=2)
    # Built on the target device so host RAM holds one tensor at a time, not the whole 6.4 GB model.
    with torch.device(device):
        model = GPTModel(cfg)
    if tiny:
        model.out_head.weight = model.tok_emb.weight
        return model
    from huggingface_hub import hf_hub_download
    from safetensors import safe_open
    path = hf_hub_download(repo_id=config["base_model"], filename="model.safetensors",
                           revision=config["base_revision"])
    # Not framework="pt": on Windows it crashed with the model already in RAM and 9 GB of commit free.
    with torch.no_grad(), safe_open(path, framework="numpy", device="cpu") as weights:
        get = lambda name: torch.tensor(weights.get_tensor(name))
        _copy(model.pos_emb.weight, get("wpe.weight"))
        _copy(model.tok_emb.weight, get("wte.weight"))
        for i, block in enumerate(model.trf_blocks):
            prefix = f"h.{i}."
            q, k, v = get(prefix + "attn.c_attn.weight").chunk(3, dim=-1)
            qb, kb, vb = get(prefix + "attn.c_attn.bias").chunk(3, dim=-1)
            for layer, w, b in zip(
                (block.att.W_query, block.att.W_key, block.att.W_value),
                (q, k, v), (qb, kb, vb)
            ):
                _copy(layer.weight, w.T)
                _copy(layer.bias, b)
            _copy(block.att.out_proj.weight, get(prefix + "attn.c_proj.weight").T)
            _copy(block.att.out_proj.bias, get(prefix + "attn.c_proj.bias"))
            _copy(block.ff.layers[0].weight, get(prefix + "mlp.c_fc.weight").T)
            _copy(block.ff.layers[0].bias, get(prefix + "mlp.c_fc.bias"))
            _copy(block.ff.layers[2].weight, get(prefix + "mlp.c_proj.weight").T)
            _copy(block.ff.layers[2].bias, get(prefix + "mlp.c_proj.bias"))
            for norm, name in ((block.norm1, "ln_1"), (block.norm2, "ln_2")):
                _copy(norm.scale, get(prefix + name + ".weight"))
                _copy(norm.shift, get(prefix + name + ".bias"))
        _copy(model.final_norm.scale, get("ln_f.weight"))
        _copy(model.final_norm.shift, get("ln_f.bias"))
        _copy(model.out_head.weight, get("wte.weight"))
        model.out_head.weight = model.tok_emb.weight
    return model


class CheckpointBlocks(torch.nn.Sequential):
    def forward(self, x):
        for block in self:
            if self.training and torch.is_grad_enabled():
                x = torch.utils.checkpoint.checkpoint(block, x, use_reentrant=False)
            else:
                x = block(x)
        return x


def add_lora(model, rank, alpha, checkpointing=True):
    # Freeze first, then use the exact LoRA wrapper from Raschka's appendix E.
    for p in model.parameters():
        p.requires_grad_(False)
    for block in model.trf_blocks:
        for att_name in ("W_query", "W_key", "W_value", "out_proj"):
            setattr(block.att, att_name,
                    LinearWithLoRA(getattr(block.att, att_name), rank, alpha))
        for j in (0, 2):
            block.ff.layers[j] = LinearWithLoRA(block.ff.layers[j], rank, alpha)
    if checkpointing:
        model.trf_blocks = CheckpointBlocks(*list(model.trf_blocks.children()))
    return model


def adapter_state(model):
    return {k: v.detach().cpu() for k, v in model.state_dict().items()
            if ".lora." in k}


def load_adapter(model, path):
    state = torch.load(path, map_location="cpu", weights_only=True)
    expected = set(adapter_state(model))
    if set(state) != expected:
        raise ValueError("adapter keys do not match this model/config")
    model.load_state_dict(state, strict=False)


def build_model(config, adapter=None, tiny=False, device="cpu"):
    model = load_pretrained(config, tiny=tiny, device=device)
    model = add_lora(model, config["lora_rank"], config["lora_alpha"])
    if adapter:
        load_adapter(model, adapter)
    # T4 cannot use BF16. Keep frozen base and LoRA in FP32; train with FP16 AMP.
    return model.to(device=device, dtype=torch.float32)
