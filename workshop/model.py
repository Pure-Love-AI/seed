"""Speaker backends for Pure Love Seed.

- TransformersChatModel: loads a small local causal LM on the RTX 3060
  (CUDA when available) and completes chat messages greedily. Optional
  `load_in_4bit=True` uses bitsandbytes NF4 4-bit quantization so a 7B
  coder fits in 12 GB VRAM (needs `pip install bitsandbytes`).
- FakeModel: scripted replies for tests / dry runs (no model needed).

The speaker only sees text messages and returns text; all capabilities live in
the workshop around it.
"""


class FakeModel:
    """Scripted speaker for tests: returns responses in order."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0
        self.seen_messages = []

    def chat(self, messages, **kwargs):
        self.seen_messages.append(list(messages))
        if self.calls >= len(self.responses):
            return '{"thought": "out of script", "final": "script exhausted"}'
        r = self.responses[self.calls]
        self.calls += 1
        return r


class TransformersChatModel:
    """Local Transformers speaker. Defaults to a small Qwen coder model."""

    def __init__(self, model_id="Qwen/Qwen2.5-Coder-3B-Instruct",
                 max_new_tokens=384, device=None, load_in_4bit=False):
        import torch
        from transformers import AutoTokenizer, AutoModelForCausalLM

        self._torch = torch
        self.model_id = model_id
        self.max_new_tokens = int(max_new_tokens)
        self.load_in_4bit = bool(load_in_4bit)
        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = device

        self.tokenizer = AutoTokenizer.from_pretrained(model_id)

        if self.load_in_4bit:
            if device != "cuda":
                raise RuntimeError("load_in_4bit=True requires a CUDA device")
            from transformers import BitsAndBytesConfig
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=torch.bfloat16,
            )
            self.model = AutoModelForCausalLM.from_pretrained(
                model_id, quantization_config=bnb_config, device_map="auto")
            self.quantization = "4bit-nf4"
        else:
            dtype = torch.bfloat16 if (device == "cuda") else torch.float32
            # transformers 4.x uses torch_dtype=; 5.x prefers dtype=
            try:
                self.model = AutoModelForCausalLM.from_pretrained(model_id, dtype=dtype)
            except TypeError:
                self.model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=dtype)
            self.model = self.model.to(device)
            self.quantization = "bf16" if device == "cuda" else "fp32"
        self.model.eval()

    def chat(self, messages, max_new_tokens=None):
        torch = self._torch
        text = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer(text, return_tensors="pt").to(self.device)
        n_new = int(max_new_tokens or self.max_new_tokens)
        with torch.no_grad():
            out = self.model.generate(
                **inputs,
                max_new_tokens=n_new,
                do_sample=False,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        gen = out[0][inputs["input_ids"].shape[1]:]
        return self.tokenizer.decode(gen, skip_special_tokens=True)

    def vram_report(self):
        """Small honest hardware receipt for the ledger."""
        torch = self._torch
        if not torch.cuda.is_available():
            return {"device": "cpu", "cuda": False}
        return {
            "device": torch.cuda.get_device_name(0),
            "cuda": True,
            "quantization": self.quantization,
            "vram_allocated_mb": round(torch.cuda.memory_allocated() / 2**20, 1),
            "vram_reserved_mb": round(torch.cuda.memory_reserved() / 2**20, 1),
            "vram_total_mb": round(torch.cuda.get_device_properties(0).total_memory / 2**20, 1),
        }
