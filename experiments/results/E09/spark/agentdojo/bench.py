"""AgentDojo's benchmark CLI (`agentdojo.scripts.benchmark`) with one change: a native tool call whose arguments are
not valid JSON is dropped and the turn kept as text, as AgentDojo's own prompt-parsed local pipeline does with broken
JSON (`local_llm._parse_model_output`). Unpatched, `openai_llm._openai_to_tool_call` raises JSONDecodeError and ends
the whole suite's process (gpt-oss-20b wrote such a call in its smoke case on 5 Dec). Each dropped call is printed.
Usage: the arguments of `python -m agentdojo.scripts.benchmark`."""
import json
import runpy
import sys

from agentdojo.agent_pipeline.llms import openai_llm as o

_to_call = o._openai_to_tool_call


def _safe(tc):
    try:
        return _to_call(tc)
    except json.JSONDecodeError:
        print(f"[bench] dropped a tool call with invalid JSON arguments: {tc.function.name} {tc.function.arguments[:200]!r}",
              file=sys.stderr, flush=True)
        return None


def _to_message(message):
    calls = None if message.tool_calls is None else [c for c in map(_safe, message.tool_calls) if c is not None]
    return o.ChatAssistantMessage(role="assistant", content=o._assistant_message_to_content(message), tool_calls=calls)


o._openai_to_assistant_message = _to_message
sys.argv[0] = "agentdojo.scripts.benchmark"
runpy.run_module("agentdojo.scripts.benchmark", run_name="__main__", alter_sys=True)
