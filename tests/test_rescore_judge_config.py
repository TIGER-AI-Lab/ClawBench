"""Regression tests for issue #459: clawbench-rescore must accept a judge
configured with the documented `api_keys` list, the same way clawbench-run
does, instead of requiring a singular `api_key`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from clawbench.eval.rescore import rescore_one, resolve_judge_config
from clawbench.runner.run_support.config import ModelConfigError


def _models_yaml(tmp_path: Path, entries: dict) -> Path:
    path = tmp_path / "models.yaml"
    path.write_text(yaml.safe_dump(entries))
    return path


def _make_run_dir(tmp_path: Path) -> Path:
    run_dir = tmp_path / "model-a" / "run-1"
    (run_dir / "data").mkdir(parents=True)
    (run_dir / "run-meta.json").write_text(
        json.dumps({"intercepted": True, "instruction": "do the task"})
    )
    (run_dir / "data" / "interception.json").write_text(
        json.dumps({"request": {"url": "https://example.test"}})
    )
    return run_dir


def test_api_keys_only_judge_is_normalized(tmp_path: Path) -> None:
    models_yaml = _models_yaml(
        tmp_path,
        {
            "judge": {
                "base_url": "https://judge.test/v1",
                "api_type": "openai",
                "api_keys": ["key-one", "key-two"],
            }
        },
    )

    cfg = resolve_judge_config(models_yaml, "judge")

    assert cfg["api_key"] == "key-one"
    assert cfg["api_keys"] == ["key-one", "key-two"]


def test_api_key_judge_is_normalized(tmp_path: Path) -> None:
    models_yaml = _models_yaml(
        tmp_path,
        {
            "judge": {
                "base_url": "https://judge.test/v1",
                "api_type": "openai",
                "api_key": "key-one",
            }
        },
    )

    cfg = resolve_judge_config(models_yaml, "judge")

    assert cfg["api_key"] == "key-one"
    assert cfg["api_keys"] == ["key-one"]


def test_judge_without_keys_is_rejected_with_model_name(tmp_path: Path) -> None:
    models_yaml = _models_yaml(
        tmp_path,
        {"judge": {"base_url": "https://judge.test/v1", "api_type": "openai"}},
    )

    with pytest.raises(ModelConfigError, match="judge"):
        resolve_judge_config(models_yaml, "judge")


def test_rescore_one_receives_the_normalized_key(tmp_path: Path) -> None:
    models_yaml = _models_yaml(
        tmp_path,
        {
            "judge": {
                "base_url": "https://judge.test/v1",
                "api_type": "openai",
                "api_keys": ["key-one"],
            }
        },
    )
    cfg = resolve_judge_config(models_yaml, "judge")
    run_dir = _make_run_dir(tmp_path)
    seen: list[str] = []

    def stub_judge(model_cfg, judge_model, instruction, intercept):
        seen.append(model_cfg["api_key"])
        return {"match": True, "reason": "fulfills it"}

    out = rescore_one(
        model_cfg=cfg,
        judge_model="judge",
        run_dir=run_dir,
        force=False,
        rubrics=["strict"],
        judge_funcs={"strict": stub_judge},
    )

    assert seen == ["key-one"]
    assert out["strict"]["match"] is True
