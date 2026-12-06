from copy import deepcopy
from unittest.mock import Mock, patch

from vita.data_model.message import UserMessage
from vita.utils import llm_utils


def test_generate_sends_only_api_parameters():
    model = "gpt-5"
    headers = {"Authorization": "Bearer test-placeholder"}
    config = {
        "name": model,
        "base_url": "https://example.invalid/v1/chat/completions",
        "headers": headers,
        "max_input_tokens": 4096,
        "cost_1m_token_dollar": {
            "prompt_price": 2,
            "completion_price": 8,
        },
        "max_tokens": 256,
        "temperature": 0.3,
        "seed": 42,
        "reasoning_effort": "high",
    }
    original_config = deepcopy(config)
    response = Mock(status_code=200)
    response.json.return_value = {
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        "choices": [{"message": {"role": "assistant", "content": "hello"}}],
    }
    with patch.object(llm_utils, "models", {model: config}):
        with patch.object(llm_utils.requests, "post", return_value=response) as post:
            message = llm_utils.generate(
                model, [UserMessage(role="user", content="hi")]
            )

    assert message.content == "hello"
    post.assert_called_once()
    args, kwargs = post.call_args
    assert args == (config["base_url"],)
    assert kwargs["headers"] == headers
    payload = kwargs["json"]
    assert payload["model"] == model
    assert payload["messages"] == [{"role": "user", "content": "hi"}]
    assert payload["max_tokens"] == 256
    assert payload["temperature"] == 0.3
    assert payload["seed"] == 42
    assert payload["reasoning_effort"] == "minimal"
    assert config == original_config
    assert not {
        "name", "base_url", "headers", "max_input_tokens", "cost_1m_token_dollar"
    }.intersection(payload)
