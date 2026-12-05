from unittest.mock import Mock, patch

import pytest

from vita.data_model.message import UserMessage
from vita.utils import llm_utils


@pytest.mark.parametrize("usage_fields", [{}, {"usage": None}])
def test_generate_preserves_response_without_usage(usage_fields):
    model = "test-model"
    config = {
        "base_url": "https://example.invalid/v1/chat/completions",
        "headers": {},
        "cost_1m_token_dollar": {
            "prompt_price": 2,
            "completion_price": 8,
        },
    }
    response = Mock(status_code=200)
    response.json.return_value = {
        "choices": [{"message": {"role": "assistant", "content": "hello"}}],
        **usage_fields,
    }
    with patch.object(llm_utils, "models", {model: config}):
        with patch.object(llm_utils.requests, "post", return_value=response):
            message = llm_utils.generate(
                model, [UserMessage(role="user", content="hi")]
            )
    assert message is not None
    assert message.content == "hello"
    assert message.usage is None
    assert message.cost is None


def test_response_cost_with_known_usage():
    model = "test-model"
    config = {"cost_1m_token_dollar": {"prompt_price": 2, "completion_price": 8}}
    with patch.object(llm_utils, "models", {model: config}):
        assert llm_utils.get_response_cost(None, model) is None
        assert llm_utils.get_response_cost(
            {"prompt_tokens": 100, "completion_tokens": 50}, model
        ) == pytest.approx(0.0006)
        assert llm_utils.get_response_cost(
            {"prompt_tokens": 0, "completion_tokens": 0}, model
        ) == 0.0
