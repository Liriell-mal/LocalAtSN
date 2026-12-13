"""Conservative token upper bounds; bytes are never reported as measured tokens.

Without an installed exact tokenizer, UTF-8 bytes bound byte-fallback tokens.
JSON/schema overhead is reserved conservatively even where a grammar is not fed
as prompt text. Actual tokenizer counts are recorded from the local runtime.
"""
import json


def budget(context, system, prompt, output, schema=None):
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    input_bound = len(json.dumps(messages, ensure_ascii=False).encode("utf-8"))
    schema_bound = len(json.dumps(schema or "json", ensure_ascii=False).encode("utf-8"))
    return {"input_token_upper_bound": input_bound, "schema_reserve": schema_bound,
            "template_reserve": 1024, "output_reserve": output,
            "fits": input_bound + schema_bound + 1024 + output <= context,
            "policy": "utf8-byte-upper-bound-v1-not-measured-tokens"}


def output_reserve(batch, minimum=1500):
    # Finite call budget scales with source and citation overhead, not document length.
    return max(minimum, sum(len(s["text"].encode("utf-8")) for s in batch) + 600 + len(batch)*60)
