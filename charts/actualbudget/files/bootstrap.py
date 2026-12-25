"""Persist the upstream OpenAPI-to-MCP schema-reference compatibility fix."""
import os
from pathlib import Path
import sys
import sysconfig

HELPER = '''
def _bundle_mcp_schema_refs(schema, components):
    """Keep referenced schemas self-contained, including recursive definitions."""
    from copy import deepcopy

    definitions = {}

    def visit(value):
        if isinstance(value, list):
            return [visit(item) for item in value]
        if not isinstance(value, dict):
            return value
        result = {key: visit(item) for key, item in value.items() if key != "$ref"}
        if "$ref" not in value:
            return result
        ref = value["$ref"]
        if not ref.startswith("#/components/"):
            raise ValueError("Unsupported OpenAPI schema reference: " + ref)
        parts = [part.replace("~1", "/").replace("~0", "~") for part in ref[2:].split("/")]
        target = {"components": components}
        for part in parts:
            target = target[part]
        key = "/".join(parts[1:])
        if key not in definitions:
            # Reserve the definition before descending so recursive refs terminate.
            definitions[key] = {}
            definitions[key] = visit(deepcopy(target))
        pointer = key.replace("~", "~0").replace("/", "~1")
        result["$ref"] = "#/$defs/" + pointer
        return result

    result = visit(deepcopy(schema))
    if definitions:
        result["$defs"] = definitions
    return result

'''


def patched_sources(root):
    root = Path(root)
    result = {}
    gen = root / 'openapi_to_mcp_generator.py'
    text = gen.read_text()
    if 'def _bundle_mcp_schema_refs(' not in text:
        old = 'def build_input_schema(operation: _OpenAPIOperation) -> dict[str, object]:'
        assert text.count(old) == 1, 'Unexpected upstream schema builder; refusing a partial patch'
        text = text.replace(old, HELPER + 'def build_input_schema(operation: _OpenAPIOperation, components=None) -> dict[str, object]:')
        old = '''    return {
        "type": "object",
        "properties": properties,
        "required": required if required else [],
    }'''
        assert text.count(old) == 1
        text = text.replace(old, '''    return _bundle_mcp_schema_refs({
        "type": "object",
        "properties": properties,
        "required": required if required else [],
    }, components or {})''')
        old = 'input_schema = build_input_schema(operation)'
        assert text.count(old) == 1
        text = text.replace(old, 'input_schema = build_input_schema(operation, spec.get("components", {}))')
    result[gen] = text
    for filename, argument in [('mcp_server_manager.py', 'resolved_operation'), ('rest_endpoints.py', 'resolved_op')]:
        path = root / filename
        text = path.read_text()
        old = 'input_schema = build_input_schema(' + argument + ')'
        new = 'input_schema = build_input_schema(' + argument + ', components)'
        if old in text:
            assert text.count(old) == 1
            text = text.replace(old, new)
        else:
            assert new in text, 'Unexpected upstream caller; refusing a partial patch'
        result[path] = text
    for path, source in result.items():
        compile(source, str(path), 'exec')
    return result


if __name__ == '__main__':
    root = Path(sysconfig.get_path('purelib')) / 'litellm/proxy/mcp_server'
    if not root.is_dir():
        root = root.parent / '_experimental' / 'mcp_server'
    files = patched_sources(root)
    for path, source in files.items():
        if path.read_text() != source:
            path.write_text(source)
    print('Applied self-contained MCP schema references; handlers and tool names unchanged.', flush=True)
    os.execv('/opt/venv/bin/litellm', ['/opt/venv/bin/litellm', *sys.argv[1:]])
