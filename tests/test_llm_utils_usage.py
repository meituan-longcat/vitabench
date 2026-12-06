import csv
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from vita.data_model.message import AssistantMessage, UserMessage
from vita.utils.csv_utils import save_results_to_csv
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
    assert isinstance(message, AssistantMessage)
    assert message.content == "hello"
    assert message.usage is None
    assert message.cost is None
    assert llm_utils.get_cost([message]) is None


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


@pytest.mark.parametrize(
    ("agent_costs", "expected_csv_value"),
    [
        ([None, None], ""),
        ([0.1, None], ""),
        ([0.0, 0.0], "0.0"),
        ([0.1, 0.2], "0.3"),
    ],
)
def test_csv_total_requires_known_costs(tmp_path, agent_costs, expected_csv_value):
    results = SimpleNamespace(
        simulations=[
            SimpleNamespace(
                task_id="task",
                trial=trial,
                reward_info=None,
                agent_cost=cost,
                user_cost=0.0,
                duration=None,
                termination_reason=None,
            )
            for trial, cost in enumerate(agent_costs)
        ],
        info=SimpleNamespace(
            environment_info=SimpleNamespace(domain_name="test"),
            agent_info=SimpleNamespace(implementation="agent", llm="fake"),
            user_info=SimpleNamespace(implementation="user", llm="fake"),
            git_commit="test",
            seed=0,
            max_steps=1,
            max_errors=1,
        ),
    )
    config = SimpleNamespace(
        save_to="results.json",
        enable_think=False,
        llm_evaluator="fake",
        max_concurrency=1,
        evaluation_type="trajectory",
    )
    metrics = SimpleNamespace(pass_at_n={}, pass_hat_ks={})
    csv_path = tmp_path / "results.csv"
    save_results_to_csv(results, csv_path, config, metrics)

    with csv_path.open(newline="") as handle:
        row = next(csv.DictReader(handle))
    assert row["total_agent_cost"] == expected_csv_value
    assert row["total_user_cost"] == "0.0"
