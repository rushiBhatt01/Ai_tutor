"""
Unified LLM Provider Abstraction for LangGraph Pipeline.

Wraps Cerebras (primary, lowest cost) and Gemini (fallback) behind
LangChain ChatModel interfaces so LangGraph nodes can swap providers
transparently.

Provider Priority:
  1. Cerebras ChatModel  (gpt-oss-120b — ~$0.10/M tokens)
  2. Gemini ChatModel    (gemini-2.5-flash-lite — free-tier / low cost)
"""

import os
import time
import json
import random
from typing import Optional, Literal
from dotenv import load_dotenv

def storyboard_generation_options(animation_enabled=False):
    return {
        "max_tokens": 6000 if animation_enabled else 3500,
        "reasoning_effort": "low" if animation_enabled else None,
    }


def _resolve_cerebras_key() -> Optional[str]:
    """Resolve Cerebras API key from env, .env file, or apikeys.json."""
    load_dotenv()
    key = os.environ.get("CEREBRAS_API_KEY", "").strip()
    if key:
        return key

    env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("CEREBRAS_API_KEY="):
                        val = line.split("=", 1)[1].strip().strip('"').strip("'")
                        if val:
                            return val
        except Exception:
            pass

    keys_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "apikeys.json"))
    if os.path.exists(keys_file):
        try:
            with open(keys_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                single = data.get("cerebras_api_key")
                if single:
                    return single.strip()
                multiple = data.get("cerebras_api_keys", [])
                if multiple:
                    return random.choice(multiple).strip()
        except Exception:
            pass
    return None


def _resolve_gemini_key() -> Optional[str]:
    """Resolve Gemini API key from env or apikeys.json."""
    load_dotenv()
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if key and key.strip():
        return key.strip()

    keys_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "apikeys.json"))
    if os.path.exists(keys_file):
        try:
            with open(keys_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                keys = data.get("api_keys", [])
                if keys:
                    return random.choice(keys)
        except Exception:
            pass
    return None


def _availability_failure(error):
    import httpx
    import openai
    for _ in range(4):
        if isinstance(error, (openai.APIStatusError, httpx.HTTPStatusError)):
            return error.response.status_code in (429, 500, 502, 503, 504)
        if isinstance(error, (openai.APIConnectionError, httpx.NetworkError, httpx.TimeoutException,
                              ConnectionError, TimeoutError)):
            return True
        error = error.__cause__
        if error is None:
            break
    return False


def _openai_transport(*, direct=False):
    import openai

    def prevent_redirect_retry(response):
        # A redirect must not opt into an SDK retry via x-should-retry.
        if response.is_redirect:
            response.headers["x-should-retry"] = "false"

    clients = {"http_client": openai.DefaultHttpxClient(
        follow_redirects=False, event_hooks={"response": [prevent_redirect_retry]})}
    if not direct:
        clients["http_async_client"] = openai.DefaultAsyncHttpxClient(follow_redirects=False)
    return clients


class CerebrasDirectChatModel:
    """
    Direct OpenAI-compatible client for Cerebras and the optional Groq retry slot.
    """
    def __init__(self, model: str, api_key: str, temperature: float = 0.3, max_tokens: int = 1500, json_mode: bool = False, response_format: Optional[dict] = None, reasoning_effort: Optional[str] = None, *, groq=False, **transport):
        import openai
        self.model = model
        endpoint = "https://api.groq.com/openai/v1" if groq else "https://api.cerebras.ai/v1"
        self.client = openai.OpenAI(base_url=endpoint, api_key=api_key,
                                    **_openai_transport(direct=True), **transport)
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.json_mode = json_mode
        self.response_format = response_format
        self.reasoning_effort = reasoning_effort

    def invoke(self, messages):
        formatted = []
        for msg in messages:
            role = "user"
            content = getattr(msg, "content", str(msg))
            type_name = getattr(msg, "type", "")
            cls_name = type(msg).__name__
            if type_name == "system" or "System" in cls_name:
                role = "system"
            elif type_name == "human" or "Human" in cls_name:
                role = "user"
            elif type_name == "ai" or "AI" in cls_name:
                role = "assistant"
            formatted.append({"role": role, "content": content})

        kwargs = {
            "model": self.model,
            "messages": formatted,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if self.response_format:
            kwargs["response_format"] = self.response_format
        elif self.json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if self.reasoning_effort:
            kwargs["reasoning_effort"] = self.reasoning_effort

        resp = self.client.chat.completions.create(**kwargs)
        content = resp.choices[0].message.content or ""

        try:
            from langchain_core.messages import AIMessage
            return AIMessage(content=content)
        except Exception:
            class _SimpleAIMessage:
                def __init__(self, c):
                    self.content = c
            return _SimpleAIMessage(content)


def get_chat_model(
    provider: Literal["cerebras", "gemini", "groq", "auto"] = "auto",
    temperature: float = 0.3,
    max_tokens: int = 4000,
    json_mode: bool = False,
    response_format: Optional[dict] = None,
    reasoning_effort: Optional[str] = None,
    timeout: Optional[float] = None,
):
    """
    Return a LangChain ChatModel instance.

    Provider resolution:
      - "auto": Try Cerebras first, fall back to Gemini.
      - "cerebras": Force Cerebras (raises if no key).
      - "gemini": Force Gemini (raises if no key).

    Args:
        provider: Which LLM backend to use.
        temperature: Sampling temperature.
        max_tokens: Max output tokens.
        json_mode: If True, request JSON-structured output.
        reasoning_effort: Optional Cerebras GPT-OSS effort (low, medium, high).

    Returns:
        A LangChain BaseChatModel instance.
    """
    cerebras_key = _resolve_cerebras_key()
    gemini_key = _resolve_gemini_key()
    if reasoning_effort not in {None, "low", "medium", "high"}:
        raise ValueError("reasoning_effort must be low, medium, or high")

    transport = {} if timeout is None else {"timeout": timeout, "max_retries": 0}
    if provider == "groq":
        key = os.getenv("GROQ_API_KEY", "").strip()
        if not key or response_format is not None or json_mode or timeout is None:
            raise ValueError("Groq requires a bounded plain-text fallback slot")
        return CerebrasDirectChatModel("openai/gpt-oss-120b", key, temperature, max_tokens,
                                       reasoning_effort=reasoning_effort, groq=True, **transport)

    model_kwargs = {}

    # ── Cerebras ──
    if provider in ("cerebras", "auto") and cerebras_key:
        cerebras_model = os.environ.get("CEREBRAS_MODEL", "gpt-oss-120b").strip()
        effective_tokens = max(max_tokens, 1500) if "gpt-oss" in cerebras_model.lower() else max_tokens

        # Strategy 1: langchain_cerebras
        try:
            from langchain_cerebras import ChatCerebras
            kwargs = {
                "model": cerebras_model,
                "api_key": cerebras_key,
                "temperature": temperature,
                "max_tokens": effective_tokens,
            }
            if reasoning_effort and "gpt-oss" in cerebras_model.lower():
                kwargs["reasoning_effort"] = reasoning_effort
            model_kwargs = {"response_format": response_format or {"type": "json_object"}} if response_format or json_mode else {}
            if model_kwargs:
                kwargs["model_kwargs"] = model_kwargs
            chat = ChatCerebras(**kwargs, **_openai_transport(), **transport)
            print(f"[LLM Provider] Using Cerebras ({cerebras_model}) via langchain_cerebras")
            return chat
        except Exception as e_cerebras:
            print("[LLM Provider] Cerebras adapter unavailable, trying ChatOpenAI")

        # Strategy 2: langchain_openai with Cerebras base_url
        try:
            from langchain_openai import ChatOpenAI
            kwargs = {
                "model": cerebras_model,
                "api_key": cerebras_key,
                "base_url": "https://api.cerebras.ai/v1",
                "temperature": temperature,
                "max_tokens": effective_tokens,
            }
            model_kwargs = {"response_format": response_format or {"type": "json_object"}} if response_format or json_mode else {}
            if reasoning_effort and "gpt-oss" in cerebras_model.lower():
                model_kwargs["reasoning_effort"] = reasoning_effort
            if model_kwargs:
                kwargs["model_kwargs"] = model_kwargs
            chat = ChatOpenAI(**kwargs, **_openai_transport(), **transport)
            print(f"[LLM Provider] Using Cerebras ({cerebras_model}) via langchain_openai")
            return chat
        except Exception as e_openai:
            print("[LLM Provider] ChatOpenAI unavailable, trying direct client")

        # Strategy 3: Direct CerebrasOpenAIAdapter (zero-dependency on LangChain wrapper)
        try:
            chat = CerebrasDirectChatModel(
                model=cerebras_model,
                api_key=cerebras_key,
                temperature=temperature,
                max_tokens=effective_tokens,
                json_mode=json_mode,
                response_format=response_format,
                reasoning_effort=reasoning_effort if "gpt-oss" in cerebras_model.lower() else None,
                **transport,
            )
            print(f"[LLM Provider] Using Cerebras ({cerebras_model}) via direct OpenAI client")
            return chat
        except Exception as e_direct:
            print("[LLM Provider] Direct Cerebras client failed")
            if provider == "cerebras":
                raise e_direct

    # ── Gemini ──
    if provider in ("gemini", "auto") and gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            kwargs = {
                "model": "gemini-2.5-flash-lite",
                "google_api_key": gemini_key,
                "client_args": {"follow_redirects": False},
                "temperature": temperature,
                "max_output_tokens": max_tokens,
            }

            # This adapter passes max_retries as total Google HTTP attempts.
            if timeout is not None:
                kwargs.update(timeout=timeout, max_retries=1)
            chat = ChatGoogleGenerativeAI(**kwargs)
            if response_format:
                schema = response_format.get("json_schema", {}).get("schema")
                if schema is None:
                    raise ValueError("Gemini fallback requires a JSON Schema response format")
                chat = chat.bind(response_mime_type="application/json", response_json_schema=schema)
            print("[LLM Provider] Using Gemini (gemini-2.5-flash-lite)")
            return chat
        except Exception as e:
            if provider == "gemini":
                raise
            print("[LLM Provider] Gemini init failed")

    raise ValueError(
        "No LLM provider available. Set CEREBRAS_API_KEY or GEMINI_API_KEY in backend/.env. "
        f"Requested provider: {provider}"
    )


def invoke_with_fallback(messages, temperature=0.3, max_tokens=4000, json_mode=False, response_format=None, reasoning_effort=None) -> str:
    """
    Invoke LLM with automatic Cerebras → Gemini fallback.

    Args:
        messages: List of LangChain message objects (SystemMessage, HumanMessage).
        temperature: Sampling temperature.
        max_tokens: Max output tokens.
        json_mode: If True, request JSON output.
        reasoning_effort: Optional Cerebras GPT-OSS reasoning effort.

    Returns:
        The LLM response content as a string.
    """
    providers = []
    if _resolve_cerebras_key():
        providers.append("cerebras")
    if _resolve_gemini_key():
        providers.append("gemini")

    if not providers:
        raise ValueError("No LLM API keys found. Set CEREBRAS_API_KEY or GEMINI_API_KEY.")

    bounded = ("cerebras" in providers and not json_mode and response_format is None
               and os.getenv("GROQ_FALLBACK_ENABLED", "").strip().lower() == "true"
               and bool(os.getenv("GROQ_API_KEY", "").strip()))
    # Use one Cerebras SDK default timeout per existing logical slot.
    slot = 60.0
    reserve = slot if "gemini" in providers else 0
    deadline = time.monotonic() + 2 * slot + reserve if bounded else None
    last_error = None
    for provider in providers:
        max_attempts = 1 if response_format or provider != "cerebras" else 2
        for attempt in range(1, max_attempts + 1):
            options = {}
            if bounded:
                started = time.monotonic()
                remaining = deadline - started
                if provider != "gemini":
                    remaining -= reserve
                if remaining < 0.001:  # Gemini converts seconds to whole milliseconds.
                    break
                options["timeout"] = min(slot, remaining)
            try:
                chat = get_chat_model(
                    provider=provider,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    response_format=response_format,
                    reasoning_effort=reasoning_effort,
                    **options,
                )
                if bounded:
                    usable = options["timeout"] - (time.monotonic() - started)
                    if usable < 0.001:
                        last_error = "TimeoutError"
                        break
                    if isinstance(chat, CerebrasDirectChatModel):
                        chat.client.timeout = usable
                    elif hasattr(chat, "bind"):
                        chat = chat.bind(timeout=usable)
                response = chat.invoke(messages)
                content = response.content if hasattr(response, "content") else str(response)
                if content and content.strip():
                    return content.strip()
                else:
                    if attempt < max_attempts:
                        time.sleep(1.0)
                        continue
                    raise ValueError(f"{provider} returned empty content")
            except Exception as e:
                last_error = type(e).__name__
                if getattr(e, "status_code", None) in range(300, 400):
                    break
                if attempt < max_attempts:
                    if bounded and _availability_failure(e):
                        provider = "groq"
                        continue
                    time.sleep(1.0)
                    continue
                print(f"[LLM Fallback] {provider} failed: {last_error}")
                break

    raise ValueError(f"All LLM providers failed. Last error: {last_error}")
