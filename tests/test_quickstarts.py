from __future__ import annotations

from openrouter_watch import config
from openrouter_watch.defaults import DEFAULT_QUICKSTARTS
from openrouter_watch.services.quickstarts import QuickstartsService


def test_default_quickstarts_are_shipped() -> None:
    service = QuickstartsService()
    result = service.list_items()

    assert result["customized"] is False
    assert len(result["items"]) == len(DEFAULT_QUICKSTARTS) == 20
    assert result["items"][0] == {
        "modelId": "tencent/hy4.1-flash",
        "label": "Tencent Hy4.1 Flash",
    }
    items = {item["modelId"]: item["label"] for item in result["items"]}
    assert "deepseek/deepseek-v4.1-flash" not in items
    assert items["deepseek/deepseek-v4.1-flash-1214"] == "DeepSeek V4.1 Flash 1214"
    assert items["deepseek/deepseek-v4.1-flash-1017"] == "DeepSeek V4.1 Flash 1017"
    assert items["openai/gpt-6.3-astra"] == "GPT-6.3 Astra"
    assert items["anthropic/claude-fable-5.2"] == "Claude Fable 5.2"
    assert "moonshotai/kimi-k3.2-flash" in items
    assert "nvidia/nemotron-3.5-super-vl" in items
    assert "~anthropic/claude-opus-latest" in items
    assert len(items) == len(result["items"])


def test_set_dedupes_persists_and_resets() -> None:
    service = QuickstartsService()
    result = service.set_items(
        [
            {"modelId": "anthropic/claude-fable-5.2", "label": "Fable"},
            {"modelId": "anthropic/claude-fable-5.2", "label": "Duplicate"},
            {"modelId": "qwen/qwen4-max"},
        ]
    )

    assert result["customized"] is True
    assert result["items"] == [
        {"modelId": "anthropic/claude-fable-5.2", "label": "Fable"},
        {"modelId": "qwen/qwen4-max", "label": "qwen/qwen4-max"},
    ]
    assert QuickstartsService().list_items() == result
    assert config.load_config()["quickstarts"] == result["items"]

    reset = service.reset()
    assert reset["customized"] is False
    assert len(reset["items"]) == len(DEFAULT_QUICKSTARTS)
    assert "quickstarts" not in config.load_config()
