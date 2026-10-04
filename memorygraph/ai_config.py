from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


@dataclass
class ProviderConfig:
    provider_name: str
    api_key: str | None = None
    model_name: str | None = None
    base_url: str | None = None


class AIConfig:
    def __init__(self) -> None:
        self.providers: dict[str, ProviderConfig] = {}
        self.load_config()

    def get_config_path(self) -> Path:
        local_path = Path(".memorygraph.env")
        if local_path.exists():
            return local_path
        return Path.home() / ".memorygraph.env"

    def load_config(self) -> None:
        path = self.get_config_path()
        if not path.exists():
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in data.items():
                self.providers[k] = ProviderConfig(provider_name=k, **v)
        except Exception:
            pass

    def save_config(self) -> None:
        path = Path(".memorygraph.env")
        if not path.exists():
            path = Path.home() / ".memorygraph.env"
        data = {k: asdict(v) for k, v in self.providers.items()}
        # Remove empty string or None for api_key/model_name/base_url if they are not set, to keep it clean.
        cleaned_data = {}
        for k, v in data.items():
            cleaned_data[k] = {ik: iv for ik, iv in v.items() if iv is not None and ik != "provider_name"}

        with open(path, "w", encoding="utf-8") as f:
            json.dump(cleaned_data, f, indent=2)

    def list_providers(self) -> list[str]:
        return list(self.providers.keys())

    def get_provider(self, name: str) -> ProviderConfig | None:
        return self.providers.get(name)

    def get_vision_client(self, provider: str) -> Any:
        config = self.get_provider(provider)
        if not config:
            raise ValueError(f"Provider {provider} not configured.")
        
        if provider == "openai":
            try:
                import openai
            except ImportError:
                raise ImportError("openai package not installed. Run: pip install openai")
            if not config.api_key:
                raise ValueError(f"API key missing for provider {provider}.")
            client_kwargs = {"api_key": config.api_key}
            if config.base_url:
                client_kwargs["base_url"] = config.base_url
            return openai.OpenAI(**client_kwargs)

        elif provider == "gemini":
            try:
                import google.generativeai as genai
            except ImportError:
                raise ImportError("google-generativeai package not installed.")
            if not config.api_key:
                raise ValueError(f"API key missing for provider {provider}.")
            genai.configure(api_key=config.api_key)
            model_name = config.model_name or "gemini-1.5-flash"
            return genai.GenerativeModel(model_name)
        
        elif provider == "anthropic":
            try:
                import anthropic
            except ImportError:
                raise ImportError("anthropic package not installed.")
            if not config.api_key:
                raise ValueError(f"API key missing for provider {provider}.")
            return anthropic.Anthropic(api_key=config.api_key)
            
        elif provider == "ollama":
            # For Ollama, we can just use the requests library or official ollama package.
            # Using openai compatible endpoint is common.
            try:
                import openai
            except ImportError:
                raise ImportError("openai package not installed (needed for ollama).")
            base_url = config.base_url or "http://localhost:11434/v1"
            return openai.OpenAI(base_url=base_url, api_key="ollama")

        else:
            raise ValueError(f"Unsupported provider: {provider}")


# Global config instance
_config_instance = None

def get_config() -> AIConfig:
    global _config_instance
    if _config_instance is None:
        _config_instance = AIConfig()
    return _config_instance

def get_vision_client(provider: str) -> Any:
    return get_config().get_vision_client(provider)

def list_providers() -> list[str]:
    return get_config().list_providers()

def load_config() -> None:
    get_config().load_config()

def save_config() -> None:
    get_config().save_config()
