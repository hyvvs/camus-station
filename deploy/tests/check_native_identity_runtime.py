"""Run in an isolated full native image, with /repo read-only and no network."""
import importlib.util
import json
from pathlib import Path
import sys
import yaml

ROOT = Path("/repo")
spec = importlib.util.spec_from_file_location("stock_identity", ROOT / "deploy/adapt_native_identity.py")
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
manifest = json.loads((ROOT / "deploy/native-identity.json").read_text(encoding="utf-8"))
brand = json.loads((ROOT / "apps/shell/lib/brand.json").read_text(encoding="utf-8"))
expected = adapter.prepare(ROOT / "upstream/deeptutor", manifest, brand)
receipt = json.loads(Path("/usr/share/camus/native-identity.json").read_text(encoding="utf-8"))
assert set(receipt["overlayHashes"]) == set(expected)
for name, text in expected.items():
    actual = Path("/app", name).read_text(encoding="utf-8")
    assert actual == text, name
    assert adapter.digest(actual) == receipt["overlayHashes"][name]
    if name.endswith(".yaml"):
        original = yaml.safe_load((ROOT / "upstream/deeptutor" / name).read_text(encoding="utf-8"))
        transformed = yaml.safe_load(actual)
        def shape(value):
            if isinstance(value, dict): return {k: shape(v) for k, v in value.items()}
            if isinstance(value, list): return [shape(v) for v in value]
            return type(value).__name__
        assert shape(original) == shape(transformed), name
print("PASS" + str(len(expected)) + " exact native stock files; YAML keys/types/protocol and canonical-brand hashes retained", flush=True)

from deeptutor.services.prompt.manager import PromptManager
from deeptutor.agents.loop.prompt_blocks import LoopPromptAssembler
from deeptutor.core.context import UnifiedContext
from deeptutor.services.session._turn_runtime_shared import _format_side_chat_context

manager = PromptManager()
for language in ["en", "zh"]:
    prompts = manager.load_prompts("chat", "agentic_chat", language)
    assert brand["name"] in prompts["general"] and "DeepTutor" not in prompts["general"]
    assembler = LoopPromptAssembler(prompts=prompts, language=language)
    ordinary = assembler._general_block(UnifiedContext(session_id="identity-fixture", user_message="Who are you?"))
    assert ordinary == prompts["general"]
    learner_text = "DeepTutor, Dito and OpenMAIC are names in my own source material."
    scoped = UnifiedContext(session_id="identity-fixture", user_message="Hi", skills_manifest=learner_text, source_manifest=learner_text)
    assert learner_text in assembler.system_prompt(context=scoped, tool_manifest="native_tool_id")
    custom_name = "Dito and DeepTutor in my own persona"
    custom_description = "My DeepTutor reading notes, unchanged"
    partner = assembler._general_block(UnifiedContext(session_id="identity-fixture", user_message="Hi", metadata={"agent_identity": {"name": custom_name, "description": custom_description}}))
    assert custom_name in partner and custom_description in partner
    transcript = "DeepTutor and Dito are literal names in the learner source."
    sidebar = _format_side_chat_context({"parent_session_id": "DeepTutor-native-ID", "conversation_messages": [{"role": "user", "content": transcript}]}, language)
    assert brand["name"] in sidebar.splitlines()[0] and transcript in sidebar and "DeepTutor-native-ID" in sidebar
    selected = _format_side_chat_context({"selected_text": transcript}, language)
    assert transcript in selected
print("PASS original en/zh PromptManager and LoopPromptAssembler identities, custom partner names/descriptions, sidebar transcript/ID and selected-text branch; no model request", flush=True)

from dataclasses import asdict
from deeptutor.capabilities.subagent.capability import _effective_config
from deeptutor.services.subagent.config import BackendConfig
custom = BackendConfig(system_prompt="My Dito and DeepTutor instructions", model="learner-selected-model", network_access=False)
assert _effective_config(custom) is custom
base = BackendConfig(model="learner-selected-model", network_access=False)
effective = _effective_config(base)
assert brand["name"] in effective.system_prompt and not base.system_prompt
assert {k: v for k, v in asdict(effective).items() if k != "system_prompt"} == {k: v for k, v in asdict(base).items() if k != "system_prompt"}
print("PASS original Skills/source prompt blocks and custom subagent instructions/model/permission fields preserved", flush=True)


from io import StringIO
from rich.console import Console
from deeptutor.runtime.banner import render_banner, LABELS
from deeptutor.__version__ import __version__
for language in LABELS:
    output = StringIO()
    Console(file=output, width=120, force_terminal=False, color_system=None).print(render_banner(language))
    rendered = output.getvalue()
    assert brand['name'] in rendered and 'tutoring engine v' + __version__ in rendered
    assert '/____/' in rendered and 'DeepTutor' not in rendered
print('PASS actual seven-language terminal rendering: canonical abstract mark/name, original engine version and attribution retained', flush=True)

from deeptutor.services.llm.openai_http_client import OPENROUTER_ATTRIBUTION_HEADERS
from deeptutor.services.mcp.oauth import CLIENT_NAME, CLIENT_URI
from deeptutor.services.calendar.ics import PRODID, UID_HOST, DEFAULT_CALENDAR_NAME, render_calendar
assert OPENROUTER_ATTRIBUTION_HEADERS == {'HTTP-Referer':brand['homepage'], 'X-OpenRouter-Title':brand['name']}
assert CLIENT_NAME == brand['name'] and CLIENT_URI == brand['homepage']
assert DEFAULT_CALENDAR_NAME == brand['name'] and UID_HOST == 'deeptutor'
assert PRODID == '-//HKUDS//DeepTutor//EN'
ical = render_calendar([], [])
assert 'X-WR-CALNAME:' + brand['name'] in ical and 'PRODID:' + PRODID in ical
print('PASS actual app attribution/consent defaults and calendar friendly name; native provenance/UID namespace retained; no network or credential request', flush=True)
