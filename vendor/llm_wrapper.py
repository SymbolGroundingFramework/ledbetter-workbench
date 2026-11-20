"""
# llm_wrapper.py -- Usage Reference

## Purpose

Single-file CLI wrapper for calling LLMs. Supports OpenRouter (cloud), Ollama (local), and a local llama.cpp server (source `llama`). Handles HTTP requests, retries, and output files. Callers never import LLM libraries directly -- they invoke this script via subprocess with input/output file paths.

## Quick Start

python llm_wrapper.py --in-file prompt.txt --out-file response.txt

## File Locations & Naming

All prompt/response files go in ./temp/. Use this exact pattern:

YYYYMMDD-hhmmssMMM_XXXXXX_prompt.txt
YYYYMMDD-hhmmssMMM_XXXXXX_response.txt

- MMM = milliseconds (3 digits, zero-padded)
- XXXXXX = random hex (secrets.token_hex(3))
- Both files share the same timestamp + hex (matched pair)

Example:
./temp/20260805-143012456_a1b2c3_prompt.txt
./temp/20260805-143012456_a1b2c3_response.txt

## Response Parsing

The LLM must return content inside <answer> tags. The caller extracts via:

start = response.find("<answer>") + len("<answer>")
end   = response.find("</answer>", start)
answer = response[start:end]

Optional <comments>...</comments> tags for notes. Parser ignores them.

## Forbidden in LLM Output

- Markdown fences (```)
- JSON
- Emojis, emoticons, kaomoji
- Unicode math symbols (U+2265 >=, U+2192 ->, U+2248 ~=)
- Tabs, carriage returns, zero-width spaces, BOM

## Recommended Prompt Structure

A well-structured prompt reduces confusion. Follow this layout when writing prompts. Each section is a labeled block, in this order:

1. <system> -- Set the AI's role.
2. <big_picture> -- Explain the overall project context.
3. <small_picture> -- Describe this specific task (no details yet).
4. <context> -- Provide background, input data, existing code.
5. <coding_specifications> -- The full coding standards from your guidelines.
6. <pre_built_files> -- List files that already exist and must NOT be re-created.
7. <rules> -- List the task-specific constraints.
8. <task> -- Give the detailed assignment.
9. <output_format> -- Specify required output format (include the template from the Universal Format Protocol).
10. <sample> -- Show a concrete example. Warn it is only an example. (Optional but encouraged.)
11. <previous_attempt> -- Only for hill-climbing loops. Omit otherwise.
12. <advice_to_improve> -- Only if criticism from a previous review is available. Omit otherwise.
13. <reminder> -- Final reminder (use the template from the Universal Format Protocol).

## Key Prompt Writing Rules

These rules prevent common failures. They are numbered 1-5 for clarity.

- Rule 1 -- Parser is source of truth. The LLM may use markdown fences despite instructions. Your code must handle both <answer> tags AND markdown fences. Prompts should still forbid fences, but be resilient.

- Rule 2 -- Use list/join pattern for prompts. Never use f-string triple quotes for templates longer than 5 lines. They break when the template contains quotes or triple-quote characters.

- Rule 3 -- Always declare pre-built files in a <pre_built_files> section. The LLM will try to re-create them if not warned. Currently pre-built: llm_wrapper.py, pipeline_exceptions.py, .pipeline_ignore, intelligence_patterns.md, coding_guidelines.txt.

- Rule 4 -- Handle None responses. Every LLM call site must check for None and handle gracefully (fallback, log, skip). An LLM timeout should not crash the pipeline.

- Rule 5 -- Every prompt is self-contained. Include coding specifications, pre-built files list, and all relevant context. Never assume the LLM remembers previous prompts.

## CLI Arguments

--in-file (--input-file, --in, --in_file)
    Required. Input prompt file.

--out-file (--output-file, --out, --out_file)
    Required. Output response file.

--source (--zone, --provider)
    Default: cloud. Options: cloud/openrouter/or, local/ollama/ol, llama/llamacpp/lc.
    `llama` calls the local llama.cpp server on 127.0.0.1:8080 (start it with
    C:\\llama.cpp\\llama_serve_no_thinking.bat -- the fast, no-reasoning config).

--temp (--temperature)
    Default: provider default. Number (0.1) or alias: very-low, low, medium, high, very-high.

--model
    Default: global setting. Override model name.

--verbose (-v)
    Default: off. Enable status messages.
"""

import os

# =====================================================================
# GLOBAL SETTINGS -- EDIT THESE
# =====================================================================

OPENROUTER_URL   = os.environ.get("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
OPENROUTER_KEY   = os.environ.get("OPENROUTER_KEY", "") or os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = "deepseek/deepseek-v4-flash"

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
OLLAMA_MODEL = "qwen3:8b"

# llama.cpp OpenAI-compatible endpoint. Start the server with
# C:\llama.cpp\llama_serve_no_thinking.bat (fast config -- reasoning off).
# The plain llama_serve.bat enables thinking and is too slow for creative use.
LLAMA_URL   = os.environ.get("LLAMA_URL", "http://127.0.0.1:8080/v1/chat/completions")
LLAMA_MODEL = "qwen3.8-27b"   # --alias set by llama_serve_no_thinking.bat

DEFAULT_SOURCE = "cloud"        # "cloud" or "local"
REASONING = os.environ.get("OPENROUTER_REASONING", "off").strip().lower()
DEFAULT_TIMEOUT = 300           # seconds per request
MAX_RETRIES = 3                 # total attempts (simple linear retry)
RETRY_DELAY = 2                 # seconds between retries
VERBOSE = False                 # set True to see status messages (--verbose flag)

# =====================================================================
# TEMPERATURE PARSING (PUBLIC)
# =====================================================================

TEMP_ALIASES = {
    "very-low": 0.1, "very_low": 0.1, "vl": 0.1,
    "low": 0.3, "l": 0.3,
    "medium": 0.5, "med": 0.5, "balanced": 0.5, "m": 0.5, "b": 0.5,
    "high": 0.7, "h": 0.7,
    "very-high": 0.9, "very_high": 0.9, "vh": 0.9,
}


def parse_temperature(val: str | None) -> float | None:
    """
    Convert CLI string to float.
    Returns None if not provided or if value is unrecognised (uses provider default).
    Accepts aliases (very-low, low, medium, balanced, high, very-high) or numeric strings.
    """
    if val is None:
        return None
    val = val.strip().lower()
    if val in TEMP_ALIASES:
        return TEMP_ALIASES[val]
    try:
        f = float(val)
        if 0.0 <= f <= 2.0:
            return f
    except ValueError:
        pass
    # Invalid value -- silently use provider default
    if VERBOSE:
        print(f"[WARNING] Invalid temperature '{val}', using provider default.", file=sys.stderr)
    return None


# =====================================================================
# SOURCE PARSING (PUBLIC)
# =====================================================================

def parse_source(val: str) -> str:
    """Normalise source aliases: 'cloud'/'openrouter'/'or' -> 'cloud',
    'local'/'ollama'/'ol' -> 'local', 'llama'/'llamacpp'/'llama.cpp'/'lc' -> 'llama'."""
    v = val.strip().lower()
    if v in ("cloud", "openrouter", "or"):
        return "cloud"
    if v in ("local", "ollama", "ol"):
        return "local"
    if v in ("llama", "llamacpp", "llama.cpp", "lc"):
        return "llama"
    raise ValueError(f"Invalid source '{val}'. Use cloud/openrouter, local/ollama, or llama.")


# =====================================================================
# I/O & HTTP INTERNALS
# =====================================================================

import json
import os
import sys
import time
from pathlib import Path
import urllib.error
import urllib.request


def _read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8-sig", errors="replace")


def _write_text(path: str, text: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8")


def _post_json(url: str, payload: dict, headers: dict, timeout: int) -> str:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _call_with_retry(url: str, payload: dict, headers: dict, timeout: int) -> str:
    """Simple retry: MAX_RETRIES attempts, RETRY_DELAY sleep on 429/5xx/net errors."""
    last_err = ""
    for attempt in range(MAX_RETRIES):
        try:
            return _post_json(url, payload, headers, timeout)
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}: {e.read().decode('utf-8', errors='replace')}"
            if e.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(last_err)
        except urllib.error.URLError as e:
            last_err = f"Network: {e.reason}"
        except Exception as e:
            last_err = f"Unexpected: {e}"
        if attempt < MAX_RETRIES - 1:
            time.sleep(RETRY_DELAY)
    raise RuntimeError(f"Failed after {MAX_RETRIES} attempts. Last error: {last_err}")


# =====================================================================
# PROVIDER IMPLEMENTATIONS (PUBLIC)
# =====================================================================

def call_openrouter(prompt: str, model: str, temp: float | None) -> str:
    """Call OpenRouter Chat Completions API. Returns assistant message content."""
    if not OPENROUTER_KEY or "YOUR" in OPENROUTER_KEY.upper():
        raise RuntimeError("OPENROUTER_KEY missing or placeholder in globals.")

    messages = [{"role": "user", "content": prompt}]

    payload = {"model": model, "messages": messages, "max_tokens": 16384}
    if temp is not None:
        payload["temperature"] = temp
    # Reasoning models spend the whole token budget thinking and return empty
    # content, which is indistinguishable from a provider failure. Extraction
    # wants the answer, so reasoning is off unless OPENROUTER_REASONING asks
    # for low/medium/high.
    if REASONING in ("off", "none", "false", "0"):
        payload["reasoning"] = {"enabled": False}
    elif REASONING in ("low", "medium", "high"):
        payload["reasoning"] = {"effort": REASONING}

    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/local-llm-wrapper",
        "X-Title": "Local LLM Wrapper",
    }

    raw = _call_with_retry(OPENROUTER_URL, payload, headers, DEFAULT_TIMEOUT)
    data = json.loads(raw)
    return data.get("choices", [{}])[0].get("message", {}).get("content", "")


def call_ollama(prompt: str, model: str, temp: float | None) -> str:
    """Call Ollama /api/generate. Returns response text."""
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "30m",
        "options": {"num_predict": 8192}
    }
    if temp is not None:
        payload["options"]["temperature"] = temp

    headers = {"Content-Type": "application/json"}
    raw = _call_with_retry(OLLAMA_URL, payload, headers, DEFAULT_TIMEOUT)
    data = json.loads(raw)
    return data.get("response") or data.get("message", {}).get("content", "")


def call_llama(prompt: str, model: str, temp: float | None) -> str:
    """Call the local llama.cpp server (OpenAI Chat Completions shape).
    Returns assistant message content. --model overrides the server alias."""
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 8192,
        "stream": False,
    }
    if temp is not None:
        payload["temperature"] = temp

    headers = {"Content-Type": "application/json"}
    raw = _call_with_retry(LLAMA_URL, payload, headers, DEFAULT_TIMEOUT)
    data = json.loads(raw)
    return data.get("choices", [{}])[0].get("message", {}).get("content", "") or ""


# =====================================================================
# CLI ENTRYPOINT
# =====================================================================

import argparse


class CleanArgParser(argparse.ArgumentParser):
    """Override error method to show only primary option names."""
    def error(self, message):
        if "the following arguments are required" in message:
            print(f"usage: {self.prog} [-h] --in-file IN_FILE --out-file OUT_FILE [--source SOURCE] [--temp TEMP] [--model MODEL] [--verbose]", file=sys.stderr)
            print(f"{self.prog}: error: the following arguments are required: --in-file, --out-file", file=sys.stderr)
        else:
            super().error(message)
        sys.exit(2)


def main():
    global VERBOSE

    parser = CleanArgParser(
        description="Single-file LLM Wrapper (OpenRouter + Ollama)",
        usage="llm_wrapper.py [-h] --in-file IN_FILE --out-file OUT_FILE [--source SOURCE] [--temp TEMP] [--model MODEL] [--verbose]",
        formatter_class=argparse.RawTextHelpFormatter
    )

    # Required -- only primary alias in help text, but all aliases accepted
    parser.add_argument("--in-file", "--input-file", "--in", "--input_file", "--in_file",
                        required=True, dest="in_file",
                        help="Input prompt file (aliases: --input-file, --in, --in_file)")
    parser.add_argument("--out-file", "--output-file", "--out", "--output_file", "--out_file",
                        required=True, dest="out_file",
                        help="Output response file (aliases: --output-file, --out, --out_file)")

    # Optional
    parser.add_argument("--source", "--zone", "--provider",
                        default=DEFAULT_SOURCE, dest="source",
                        help=f"Source: cloud/openrouter, local/ollama, or llama (default: {DEFAULT_SOURCE})")
    parser.add_argument("--temp", "--temperature",
                        default=None, dest="temp",
                        help="Temperature: number (0.1) or alias (very-low, low, medium, high, very-high).\n"
                             "Invalid values silently use provider default. Omit for provider default.")
    parser.add_argument("--model",
                        default=None, dest="model",
                        help="Override model name (default: global setting for source)")
    parser.add_argument("--verbose", "-v",
                        action="store_true", dest="verbose",
                        help="Enable status messages (off by default)")

    args = parser.parse_args()
    if args.verbose:
        VERBOSE = True

    # Resolve settings
    try:
        source = parse_source(args.source)
        temperature = parse_temperature(args.temp)
        if args.model:
            model = args.model
        elif source == "cloud":
            model = OPENROUTER_MODEL
        elif source == "llama":
            model = LLAMA_MODEL
        else:
            model = OLLAMA_MODEL
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    # Load prompt
    try:
        prompt = _read_text(args.in_file)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    # Dispatch
    if VERBOSE:
        print(f"-> Calling [{source.upper()}] model: {model} | temp: {temperature if temperature is not None else 'provider-default'}", file=sys.stderr)
    try:
        if source == "cloud":
            response = call_openrouter(prompt, model, temperature)
        elif source == "llama":
            response = call_llama(prompt, model, temperature)
        else:
            response = call_ollama(prompt, model, temperature)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    # Save
    _write_text(args.out_file, response or "")
    if VERBOSE:
        print(f"Written to {args.out_file}", file=sys.stderr)


if __name__ == "__main__":
    main()
