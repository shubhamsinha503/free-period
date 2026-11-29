"""Optional LLM + TTS providers. Every function returns None on any failure so callers fall back to demo mode."""
import json
import os
import time

import httpx


def provider() -> str:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_URL"):
        return "ollama"
    return "demo"


def _merge(messages: list[dict]) -> list[dict]:
    # providers expect alternating roles starting with the user; merge repeats (e.g. after a crisis turn)
    out = []
    for m in messages:
        if out and out[-1]["role"] == m["role"]:
            out[-1] = {"role": m["role"], "content": out[-1]["content"] + "\n" + m["content"]}
        else:
            out.append(dict(m))
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


def chat(system: str, messages: list[dict]) -> str | None:
    msgs, p = _merge(messages), provider()
    try:
        if p == "anthropic":
            r = httpx.post("https://api.anthropic.com/v1/messages", timeout=40, headers={
                "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"}, json={
                "model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5"), "max_tokens": 700,
                "system": system, "messages": msgs})
            r.raise_for_status()
            return "".join(b.get("text", "") for b in r.json()["content"]).strip() or None
        if p == "openai":
            r = httpx.post("https://api.openai.com/v1/chat/completions", timeout=40, headers={
                "Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}, json={
                "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                "messages": [{"role": "system", "content": system}, *msgs]})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip() or None
        if p == "ollama":
            r = httpx.post(os.environ["OLLAMA_URL"].rstrip("/") + "/api/chat", timeout=120, json={
                "model": os.environ.get("OLLAMA_MODEL", "llama3.2:3b"), "stream": False, "keep_alive": "30m", "options": {"num_predict": 220},
                "messages": [{"role": "system", "content": system}, *msgs]})
            r.raise_for_status()
            return r.json()["message"]["content"].strip() or None
    except Exception as e:
        print(f"LLM error ({p}), using demo mode:", e)
    return None


def chat_stream(system: str, messages: list[dict]):
    """Yield reply pieces as they are generated. Only Ollama streams (CPU is slow); other providers yield one piece."""
    if provider() != "ollama":
        reply = chat(system, messages)
        if reply:
            yield reply
        return
    try:
        with httpx.stream("POST", os.environ["OLLAMA_URL"].rstrip("/") + "/api/chat", timeout=120, json={
                "model": os.environ.get("OLLAMA_MODEL", "llama3.2:3b"), "stream": True, "keep_alive": "30m",
                "options": {"num_predict": 160}, "messages": [{"role": "system", "content": system}, *_merge(messages)]}) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if line:
                    piece = json.loads(line).get("message", {}).get("content", "")
                    if piece:
                        yield piece
    except Exception as e:
        print("LLM stream error (ollama):", e)


RISK_PROMPT = (
    "You are a safety screener for a wellbeing app used by school teachers in India. Messages may be in English, Hindi or "
    "Hinglish. Decide if the message suggests the writer may be thinking about suicide, self-harm or not wanting to be alive. "
    "Count indirect signs: goodbye letters, wanting to sleep forever or not wake up, others being better off without them, "
    "nothing left to live for, looking up ways or methods, not wanting to be in this world, wishing everything would end. "
    "Everyday exaggerations about work are NOT risk: 'this workload is killing me', 'dying to know', 'I'd kill for a holiday', "
    "'end the lesson', 'done with marking'. Reply with exactly one word: HIGH (intent, plan, method or wish to die), "
    "CONCERN (indirect hopelessness or not wanting to be here), or NONE.")


def risk(text: str) -> str | None:
    """Second safety net after the word rules: 'high', 'concern', 'none', or None if no AI is available or it fails."""
    p = provider()
    if p == "demo":
        return None
    msgs = [{"role": "user", "content": text[:1000]}]
    try:
        if p == "ollama":
            # shortcut: separate system prompt evicts the chat prompt cache on a single-slot CPU Ollama; acceptable for safety
            r = httpx.post(os.environ["OLLAMA_URL"].rstrip("/") + "/api/chat", timeout=60, json={
                "model": os.environ.get("OLLAMA_MODEL", "llama3.2:3b"), "stream": False, "keep_alive": "30m",
                "options": {"num_predict": 4, "temperature": 0}, "messages": [{"role": "system", "content": RISK_PROMPT}, *msgs]})
            r.raise_for_status()
            out = r.json()["message"]["content"]
        else:
            out = chat(RISK_PROMPT, msgs) or ""
        out = out.strip().upper()
        return "high" if out.startswith("HIGH") else "concern" if out.startswith("CONCERN") else "none" if out.startswith("NONE") else None
    except Exception as e:
        print("Risk check error:", e)
    return None


def vision_available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))  # the local text model can't read images


def read_image(prompt: str, b64: str, media_type: str) -> str | None:
    """Ask Claude about one image. Returns its text reply, or None on any failure."""
    if not vision_available():
        return None
    try:
        r = httpx.post("https://api.anthropic.com/v1/messages", timeout=60, headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"}, json={
            "model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5"), "max_tokens": 800,
            "messages": [{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": b64}},
                {"type": "text", "text": prompt}]}]})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json()["content"]).strip() or None
    except Exception as e:
        print("Vision error:", e)
    return None


def warm(system: str) -> None:
    """Ollama only: load the model and cache the shared prompt so the first real chat starts fast. Retries while Ollama boots."""
    for _ in range(60):
        try:
            httpx.post(os.environ["OLLAMA_URL"].rstrip("/") + "/api/chat", timeout=300, json={
                "model": os.environ.get("OLLAMA_MODEL", "llama3.2:3b"), "stream": False, "keep_alive": "30m",
                "options": {"num_predict": 1}, "messages": [{"role": "system", "content": system}, {"role": "user", "content": "hi"}]
            }).raise_for_status()
            return
        except Exception:
            time.sleep(5)


def tts_available() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY"))


def tts(text: str) -> bytes | None:
    """Natural voice via OpenAI TTS (handles Hindi and English). Browser voices are the fallback."""
    if not tts_available():
        return None
    try:
        r = httpx.post("https://api.openai.com/v1/audio/speech", timeout=40, headers={
            "Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}, json={
            "model": os.environ.get("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"), "voice": os.environ.get("OPENAI_TTS_VOICE", "coral"),
            "input": text[:4000], "instructions": "Speak slowly, softly and warmly, like a calm friend.", "response_format": "mp3"})
        r.raise_for_status()
        return r.content
    except Exception as e:
        print("TTS error, browser voice will be used:", e)
    return None
