import importlib.util
from pathlib import Path
from typing import Any
from . import registry as reg


def execute(tool_id: str, inputs: dict[str, Any]) -> dict[str, Any]:
    tool = reg.get_tool(tool_id)
    if not tool:
        return {"status": "error", "detail": f"Unknown tool: {tool_id}"}
    if tool.status != "approved":
        return {"status": "error", "detail": f"Tool '{tool_id}' is not approved"}

    handler_path = Path(tool.handler_path)
    if not handler_path.is_absolute():
        handler_path = Path(__file__).parent.parent / handler_path
    if not handler_path.exists():
        return {"status": "error", "detail": f"Handler not found: {handler_path}"}

    try:
        spec = importlib.util.spec_from_file_location(tool_id, handler_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.handler(inputs)
        return result
    except Exception as e:
        return {"status": "error", "detail": str(e)}
