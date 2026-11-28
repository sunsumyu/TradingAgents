"""LL provider and model listing endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from tradingagents.llm_clients.api_key_env import PROVIDER_API_KEY_ENV
from tradingagents.llm_clients.model_catalog import MODEL_OPTIONS

from ..schemas import LlmTestRequest, LlmTestResponse, ModelInfo, ProviderInfo

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/api/providers")
async def list_providers():
    """Return all LLM providers with their API key env vars and model options."""
    providers: list[ProviderInfo] = []

    for provider_name in MODEL_OPTIONS:
        mode_options = MODEL_OPTIONS[provider_name]
        models: dict[str, list[ModelInfo]] = {}
        for mode, option_list in mode_options.items():
            models[mode] = [
                ModelInfo(label=label, id=model_id)
                for label, model_id in option_list
            ]

        providers.append(
            ProviderInfo(
                name=provider_name,
                api_key_env=PROVIDER_API_KEY_ENV.get(provider_name),
                models=models,
            )
        )

    return providers


@router.get("/api/models/{provider}")
async def get_models(provider: str, proxy_url: str | None = None, api_key: str | None = None):
    """Return model options for a specific provider.

    If proxy_url is provided, attempt to query the proxy's /v1/models endpoint.
    Falls back to hardcoded models if proxy query fails or proxy_url is not provided.
    """
    import httpx

    provider_lower = provider.lower()

    if proxy_url:
        try:
            import re
            raw_base = proxy_url.strip().rstrip("/")
            clean_base = re.sub(r"/(?:chat/)?completions/?$", "", raw_base, flags=re.IGNORECASE)
            clean_base = re.sub(r"/(?:v1/)?messages/?$", "", clean_base, flags=re.IGNORECASE).rstrip("/")

            models_urls = [
                f"{clean_base}/v1/models",
                f"{clean_base}/models",
            ]
            if clean_base.endswith("/v1"):
                models_urls.insert(0, f"{clean_base}/models")
                parent = clean_base[:-3].rstrip("/")
                if parent:
                    models_urls.append(f"{parent}/models")

            if "/anthropic" in clean_base:
                swapped = clean_base.replace("/anthropic", "/openai")
                models_urls.extend([f"{swapped}/v1/models", f"{swapped}/models"])
                if swapped.endswith("/v1"):
                    models_urls.append(f"{swapped[:-3]}/models")

            headers = {}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
                headers["x-api-key"] = api_key
                headers["anthropic-version"] = "2023-06-01"

            async with httpx.AsyncClient(timeout=5.0) as client:
                for url in models_urls:
                    try:
                        response = await client.get(url, headers=headers)
                        if response.status_code == 200:
                            data = response.json()
                            if "data" in data and isinstance(data["data"], list):
                                candidate_items = data["data"]
                                if provider_lower == "anthropic":
                                    matching = [m for m in candidate_items if "anthropic" in m.get("endpoints", [])]
                                    if matching:
                                        candidate_items = matching
                                models = [
                                    ModelInfo(label=m.get("id", m.get("name", "Unknown")), id=m["id"])
                                    for m in candidate_items if "id" in m
                                ]
                                if models:
                                    return {
                                        "name": provider_lower,
                                        "api_key_env": PROVIDER_API_KEY_ENV.get(provider_lower),
                                        "quick": models,
                                        "deep": models,
                                        "source": "proxy",
                                    }
                    except Exception:
                        continue
        except Exception as e:
            logger.warning(f"Failed to query proxy models: {e}")

    if provider_lower not in MODEL_OPTIONS:
        raise HTTPException(status_code=404, detail=f"Provider '{provider}' not found")

    mode_options = MODEL_OPTIONS[provider_lower]
    models: dict[str, list[ModelInfo]] = {}
    for mode, option_list in mode_options.items():
        models[mode] = [
            ModelInfo(label=label, id=model_id)
            for label, model_id in option_list
        ]

    return {
        "name": provider_lower,
        "api_key_env": PROVIDER_API_KEY_ENV.get(provider_lower),
        "quick": models.get("quick", []),
        "deep": models.get("deep", []),
        "source": "hardcoded",
    }


def _short_llm_error(exc: Exception) -> str:
    """Condense an LLM SDK exception into a single human-readable line."""
    import re

    msg = str(exc)
    # Provider SDKs embed a JSON body in the message; pull out the useful bit.
    m = re.search(r"['\"]message['\"]\s*:\s*['\"](.+?)['\"]", msg)
    if m:
        msg = m.group(1)
    msg = " ".join(msg.split())
    return msg[:300] or exc.__class__.__name__


@router.post("/api/llm-test", response_model=LlmTestResponse)
async def llm_test(request: LlmTestRequest):
    """Probe an LLM provider/model with a minimal call.

    Unlike the plain backend health check, this actually reaches the configured
    model so expired keys, wrong base URLs and insufficient balances surface
    before a full analysis is started.
    """
    provider = (request.provider or "").strip().lower()
    model = (request.model or "").strip()
    if not provider or not model:
        return LlmTestResponse(
            ok=False, message="请先选择平台与模型", provider=provider, model=model
        )

    def _probe() -> LlmTestResponse:
        from langchain_core.messages import HumanMessage

        from tradingagents.llm_clients.factory import create_llm_client

        try:
            kwargs: dict = {}
            if request.api_key:
                kwargs["api_key"] = request.api_key
            # A probe should fail fast: no SDK retry backoff (a bad key would
            # otherwise take ~20s+ and race the client's own timeout), and a
            # hard per-request timeout so the endpoint always answers promptly.
            kwargs.setdefault("max_retries", 0)
            kwargs.setdefault("timeout", 20)
            client = create_llm_client(provider, model, request.backend_url, **kwargs)
            llm = client.get_llm()
            llm.invoke([HumanMessage(content="ping")])
            return LlmTestResponse(
                ok=True, message="LLM 连接正常", provider=provider, model=model
            )
        except Exception as e:  # noqa: BLE001 - surface any provider failure
            logger.warning("LLM test failed for %s/%s: %s", provider, model, e)
            return LlmTestResponse(
                ok=False,
                message=_short_llm_error(e),
                provider=provider,
                model=model,
            )

    # SDKs are synchronous; keep the event loop responsive.
    import anyio

    return await anyio.to_thread.run_sync(_probe)
