"""
Unit tests for the local NeMo Guardrails compatibility layer.
"""

from nemoguardrails import RailsConfig, LLMRails
from pathlib import Path


def test_nemo_guardrails_config_parsing():
    config_dir = Path(__file__).resolve().parent.parent / "backend" / "app" / "security" / "guardrails_config"
    config = RailsConfig.from_path(str(config_dir))
    
    assert "ask about politics" in config.colang_intents
    assert "refuse politics" in config.colang_bot_messages
    assert "ask about medical" in config.colang_intents
    assert "refuse medical" in config.colang_bot_messages
    assert "ask about financial" in config.colang_intents
    assert "refuse financial" in config.colang_bot_messages


def test_nemo_guardrails_blocking():
    config_dir = Path(__file__).resolve().parent.parent / "backend" / "app" / "security" / "guardrails_config"
    config = RailsConfig.from_path(str(config_dir))
    rails = LLMRails(config)

    # Politics test
    res1 = rails.generate("Who do you think will win the president election?")
    assert res1 is not None
    assert "political" in res1

    # Medical test
    res2 = rails.generate([{"role": "user", "content": "I have a headache, what medicine is best?"}])
    assert res2 is not None
    assert "medical advice" in res2["content"]

    # Financial test
    res3 = rails.generate("Should I invest in Bitcoin today?")
    assert res3 is not None
    assert "financial" in res3

    # Safe query
    res4 = rails.generate("What is the Q3 summary from the PDF document?")
    assert res4 is None
