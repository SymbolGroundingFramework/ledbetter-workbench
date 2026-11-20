# vendor/

`llm_wrapper.py` is the approved LLM egress point, copied unmodified from
`C:\english_to_khmer\llm_wrapper.py` on 2026-11-09 (SHA-256
`60058FF26C5672C9C4EB7AE3B55775BD989FB6B17C6F501E0E582720DB65C085`).

The Workbench never imports an LLM client directly. `src/ledbetter/llm_extract.py`
shells out to this file, so credential handling, retries, timeouts and provider
selection stay in one audited place.

## One local patch

`call_qwen()` now sends `chat_template_kwargs: {"enable_thinking": false}` when
thinking is disabled (the wrapper's documented default). Without it, Qwen3.8
spent the whole output budget on `reasoning_content` and the call failed as
truncated. Measured on the local llama.cpp server at `127.0.0.1:8080`.
Everything else is byte-identical to the source copy; re-vendoring should
re-apply this patch.

## Providers

- `--llm-source cloud` — OpenRouter (needs a key; may be rate/limit blocked).
- `--llm-source qwen` — local llama.cpp server, no key, no network egress.
- `--llm-source local` — Ollama, if running.
- `--llm-source mercury` — OpenRouter registry key.

Local is the only mode that keeps the file-in-only promise. Cloud is opt-in and
sends the source text to a provider; the CLI requires `--llm` explicitly.
