"""#306 model arguments: no real binary, account, network or MIDI access."""
from unittest.mock import Mock

import pytest

from fm9 import ai_settings, planner


INVALID = ['x&calc', 'x|calc', 'x^calc', 'x%PATH%', 'x"q', "x'q", 'x\nq',
           'x\rq', 'x\tq', 'x q', 'x;q', 'x>q', 'x<q', 'x(q)', 'x`q',
           'x\\q', '--help', '-model', ' model', 'model ', 'caf\u00e9',
           'x' * 129, True, 12, None, ['sonnet']]


@pytest.mark.parametrize('model', ['', 'sonnet', 'claude-test-1', 'vendor/model:1.2',
                                  'Model_1', 'x' * 128])
def test_supported_ascii_model_ids_and_blank_remain_unchanged(model):
    assert planner.validate_cli_model(model) == model


@pytest.mark.parametrize('model', INVALID)
def test_model_input_is_strict_without_coercion_or_normalization(model):
    with pytest.raises(ValueError, match='CLI model'):
        planner.validate_cli_model(model)


@pytest.mark.parametrize('backend', ['cli', 'grok'])
@pytest.mark.parametrize('model', INVALID)
def test_invalid_save_preserves_the_file_and_environment(tmp_path, monkeypatch, backend, model):
    path = tmp_path / 'settings.json'
    monkeypatch.setenv('TONECOMMAND_AI_SETTINGS', str(path))
    original = b'{"backend":"cli","models":{"cli":"sonnet"},"keys":{}}'
    path.write_bytes(original)
    apply = Mock()
    monkeypatch.setattr(ai_settings, 'apply_to_env', apply)
    with pytest.raises(ValueError, match='CLI model'):
        ai_settings.save(dict(backend=backend, model=model))
    assert path.read_bytes() == original
    apply.assert_not_called()


@pytest.mark.parametrize('backend', ['cli', 'grok'])
def test_selecting_a_legacy_invalid_saved_model_cannot_persist_it(tmp_path, monkeypatch, backend):
    import json
    path = tmp_path / 'settings.json'
    monkeypatch.setenv('TONECOMMAND_AI_SETTINGS', str(path))
    original = json.dumps(dict(backend=backend, models={backend:'x&calc'})).encode()
    path.write_bytes(original)
    with pytest.raises(ValueError, match='CLI model'):
        ai_settings.save(dict(backend=backend))
    assert path.read_bytes() == original


@pytest.mark.parametrize('entry', ['blocking', 'streaming', 'grok'])
@pytest.mark.parametrize('model', [m for m in INVALID if type(m) is str])
def test_environment_values_are_refused_before_any_process(entry, model, monkeypatch):
    monkeypatch.setenv('CLAUDE_CLI_MODEL', model)
    monkeypatch.setenv('GROK_CLI_MODEL', model)
    monkeypatch.setattr(planner, 'find_claude_cli', lambda: 'claude.cmd')
    monkeypatch.setattr(planner, 'find_grok_cli', lambda: 'grok.cmd')
    run, popen = Mock(), Mock()
    monkeypatch.setattr(planner.subprocess, 'run', run)
    monkeypatch.setattr(planner.subprocess, 'Popen', popen)
    with pytest.raises(ValueError, match='CLI model'):
        if entry == 'blocking':
            planner._plan_via_cli('tone', '{}', '{}')
        elif entry == 'streaming':
            planner._cli_stream_text('tone')
        else:
            planner._plan_via_grok_cli('tone', '{}', '{}')
    run.assert_not_called()
    popen.assert_not_called()


def test_api_model_id_does_not_gain_cli_restrictions(tmp_path, monkeypatch):
    path = tmp_path / 'settings.json'
    monkeypatch.setenv('TONECOMMAND_AI_SETTINGS', str(path))
    monkeypatch.setattr(ai_settings, 'apply_to_env', lambda value: value)
    model = 'vendor/model with a space'
    result = ai_settings.save(dict(backend='openai', baseUrl='http://h/v1', model=model))
    assert result.model_for() == model


def test_empty_environment_keeps_claude_default_and_grok_optional(monkeypatch):
    monkeypatch.setenv('CLAUDE_CLI_MODEL', '')
    monkeypatch.setenv('GROK_CLI_MODEL', '')
    assert planner.cli_model() == planner.CLI_MODEL
    assert planner._cli_model_setting('GROK_CLI_MODEL') == ''


def test_dotenv_syntax_is_parsed_but_result_must_pass_validation(tmp_path, monkeypatch):
    path = tmp_path / '.env'
    monkeypatch.setattr(planner, '_env_path', lambda: path)
    monkeypatch.delenv('CLAUDE_CLI_MODEL', raising=False)
    path.write_text('CLAUDE_CLI_MODEL="sonnet"  # configured alias\n', encoding='utf-8')
    assert planner.cli_model() == 'sonnet'
    path.write_text('CLAUDE_CLI_MODEL="x&calc"\n', encoding='utf-8')
    with pytest.raises(ValueError, match='CLI model'):
        planner.cli_model()
