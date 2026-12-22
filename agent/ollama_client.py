"""
Ollama client wrapper — all LLM calls go through here.
Model: llama3.2 (local, free, offline)
"""

import ollama


MODEL = "llama3.2"


def chat(messages: list[dict], system: str = None) -> str:
    """Send a chat prompt and return the response text."""
    full_messages = []
    if system:
        full_messages.append({"role": "system", "content": system})
    full_messages.extend(messages)

    response = ollama.chat(
        model=MODEL,
        messages=full_messages,
        options={"temperature": 0.7},
    )
    return response["message"]["content"].strip()


def ask(prompt: str, system: str = None) -> str:
    """Single-turn ask — shorthand for one user message."""
    return chat([{"role": "user", "content": prompt}], system=system)
