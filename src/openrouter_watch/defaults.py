from __future__ import annotations

from typing import Final

# Curated default quick-start models shipped with the app.
# Validated against the live OpenRouter catalog (26 Dec 2026 rankings).
DEFAULT_QUICKSTARTS: Final[tuple[dict[str, str], ...]] = (
    {"modelId": "tencent/hy4.1-flash", "label": "Tencent Hy4.1 Flash"},
    {"modelId": "z-ai/glm-5.3-flash", "label": "GLM 5.3 Flash"},
    {"modelId": "openai/gpt-6-luna", "label": "GPT-6 Luna"},
    {"modelId": "openai/gpt-6.3-astra", "label": "GPT-6.3 Astra"},
    {"modelId": "anthropic/claude-opus-5.6", "label": "Claude Opus 5.6"},
    {"modelId": "anthropic/claude-fable-5.2", "label": "Claude Fable 5.2"},
    {"modelId": "moonshotai/kimi-k3.1-pro", "label": "Kimi K3.1 Pro"},
    {"modelId": "deepseek/deepseek-v4.1-flash-1214", "label": "DeepSeek V4.1 Flash 1214"},
    {"modelId": "moonshotai/kimi-k3.2-flash", "label": "Kimi K3.2 Flash"},
    {"modelId": "meta/muse-ember-1.1", "label": "Muse Ember 1.1"},
    {"modelId": "minimax/minimax-m3.1-flash", "label": "MiniMax M3.1 Flash"},
    {"modelId": "deepseek/deepseek-v4.1-flash-1017", "label": "DeepSeek V4.1 Flash 1017"},
    {"modelId": "tencent/hy4-flash", "label": "Tencent Hy4 Flash"},
    {"modelId": "nvidia/nemotron-3.5-super-vl", "label": "NVIDIA Nemotron 3.5 Super VL"},
    {"modelId": "openai/gpt-6-sol", "label": "GPT-6 Sol"},
    {"modelId": "anthropic/claude-sonnet-5.6", "label": "Claude Sonnet 5.6"},
    {"modelId": "anthropic/claude-haiku-5.5", "label": "Claude Haiku 5.5"},
    {"modelId": "~openai/gpt-sol-latest", "label": "GPT Sol Latest"},
    {"modelId": "~anthropic/claude-opus-latest", "label": "Claude Opus Latest"},
    {"modelId": "~anthropic/claude-sonnet-latest", "label": "Claude Sonnet Latest"},
)
