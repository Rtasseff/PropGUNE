"""Ollama API client."""

import requests
import yaml
from pathlib import Path


_config = None


def load_config(config_path=None):
    """Load configuration from YAML file.

    Args:
        config_path: Path to config.yaml. Defaults to config.yaml in the
                     project root (parent of the propgune package).
    """
    global _config
    if config_path is None:
        config_path = Path(__file__).parent.parent / "config.yaml"
    with open(config_path) as f:
        _config = yaml.safe_load(f)
    return _config


def get_config():
    """Return the loaded config, loading defaults if needed."""
    if _config is None:
        load_config()
    return _config


def chat(messages, model=None, temperature=None, num_ctx=None):
    """Send a chat completion request to Ollama.

    Args:
        messages:    List of {"role": str, "content": str} dicts.
        model:       Model name override (uses config editor model if None).
        temperature: Temperature override.
        num_ctx:     Context window override.

    Returns:
        The assistant's response text.

    Raises:
        ConnectionError: If Ollama is not reachable.
        RuntimeError:    If the API returns an error.
    """
    cfg = get_config()
    model = model or cfg["models"]["editor"]
    temperature = temperature if temperature is not None else cfg["generation"]["temperature"]
    num_ctx = num_ctx or cfg["generation"]["num_ctx"]
    base_url = cfg["ollama"]["base_url"]
    timeout = cfg["ollama"]["timeout"]

    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_ctx": num_ctx,
        },
    }

    try:
        resp = requests.post(f"{base_url}/api/chat", json=payload, timeout=timeout)
    except requests.ConnectionError:
        raise ConnectionError(
            f"Cannot reach Ollama at {base_url}. Is 'ollama serve' running?"
        )

    if resp.status_code != 200:
        raise RuntimeError(f"Ollama API error {resp.status_code}: {resp.text}")

    return resp.json()["message"]["content"]


def is_available():
    """Check whether Ollama is running and reachable."""
    cfg = get_config()
    try:
        resp = requests.get(f"{cfg['ollama']['base_url']}/api/tags", timeout=5)
        return resp.status_code == 200
    except requests.ConnectionError:
        return False


def list_models():
    """Return list of locally available model names."""
    cfg = get_config()
    resp = requests.get(f"{cfg['ollama']['base_url']}/api/tags", timeout=10)
    if resp.status_code != 200:
        return []
    return [m["name"] for m in resp.json().get("models", [])]
