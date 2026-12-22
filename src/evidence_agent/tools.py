"""Typed tool registry with permission scopes.

A tool runs only if the caller holds every required scope. Argument
schemas are typed (required fields, JSON types, no unknown arguments)
and may add ``enum``, ``minimum``/``maximum`` (numbers), and
``min_length``/``max_length`` (strings) constraints. Scope checks run
before schema validation and before any function call; blocks are
counted and traced. Trace details carry argument names and a SHA-256
hash of the canonical arguments, never raw argument values.

``describe()`` renders the registry as MCP-style tool definitions
(name, description, JSON Schema ``inputSchema``, annotations) plus an
``x-required-scopes`` extension field, so an agent client can see the
permission each tool needs before calling it.
"""
from .replay import hash_value


class PermissionError_(Exception):
    pass


class ToolError(Exception):
    pass


TYPES = {"string": str, "number": (int, float), "integer": int,
         "boolean": bool, "array": list, "object": dict}


class ToolRegistry:
    def __init__(self, trace=None):
        self._tools = {}
        self.trace = trace
        self.blocked = 0
        self.executed = 0

    def register(self, name, fn, schema, required_scopes, description="",
                 read_only=False):
        if name in self._tools:
            raise ValueError(f"duplicate tool {name}")
        if not callable(fn):
            raise ValueError("fn must be callable")
        for field, spec in schema.items():
            if spec.get("type") not in TYPES:
                raise ValueError(f"unknown type for {field}")
        self._tools[name] = {"fn": fn, "schema": schema,
                             "scopes": set(required_scopes),
                             "description": description,
                             "read_only": bool(read_only)}
        return name

    def _validate(self, name, args):
        schema = self._tools[name]["schema"]
        if not isinstance(args, dict):
            raise ToolError("args must be an object")
        for field, spec in schema.items():
            if spec.get("required") and field not in args:
                raise ToolError(f"missing required arg {field}")
            if field not in args:
                continue
            value = args[field]
            if spec["type"] in ("integer", "number") and isinstance(value, bool):
                raise ToolError(f"{field} must be {spec['type']}")
            if not isinstance(value, TYPES[spec["type"]]):
                raise ToolError(f"{field} must be {spec['type']}")
            if "enum" in spec and value not in spec["enum"]:
                raise ToolError(f"{field} must be one of {spec['enum']}")
            if spec["type"] in ("integer", "number"):
                if "minimum" in spec and value < spec["minimum"]:
                    raise ToolError(f"{field} must be >= {spec['minimum']}")
                if "maximum" in spec and value > spec["maximum"]:
                    raise ToolError(f"{field} must be <= {spec['maximum']}")
            if spec["type"] == "string":
                if "min_length" in spec and len(value) < spec["min_length"]:
                    raise ToolError(f"{field} must be at least {spec['min_length']} characters")
                if "max_length" in spec and len(value) > spec["max_length"]:
                    raise ToolError(f"{field} must be at most {spec['max_length']} characters")
        extra = set(args) - set(schema)
        if extra:
            raise ToolError(f"unknown args: {sorted(extra)}")

    def call(self, name, args, granted_scopes):
        if name not in self._tools:
            raise ToolError(f"unknown tool {name}")
        missing = self._tools[name]["scopes"] - set(granted_scopes or [])
        if missing:
            self.blocked += 1
            if self.trace:
                self.trace.record("tool.blocked",
                                  {"tool": name, "missing_scopes": sorted(missing)})
            raise PermissionError_(f"missing scopes: {sorted(missing)}")
        self._validate(name, args)
        result = self._tools[name]["fn"](**args)
        self.executed += 1
        if self.trace:
            self.trace.record("tool.call", {"tool": name, "args": sorted(args),
                                            "args_hash": hash_value(args)})
        return result

    def list_tools(self):
        return sorted(self._tools)

    def required_scopes(self, name):
        if name not in self._tools:
            raise ToolError(f"unknown tool {name}")
        return sorted(self._tools[name]["scopes"])

    def describe(self):
        """MCP-style tool definitions, sorted by name for determinism."""
        definitions = []
        for name in self.list_tools():
            tool = self._tools[name]
            properties = {}
            required = []
            for field in sorted(tool["schema"]):
                spec = tool["schema"][field]
                prop = {"type": spec["type"]}
                if spec.get("description"):
                    prop["description"] = spec["description"]
                for key in ("enum", "minimum", "maximum"):
                    if key in spec:
                        prop[key] = spec[key]
                if "min_length" in spec:
                    prop["minLength"] = spec["min_length"]
                if "max_length" in spec:
                    prop["maxLength"] = spec["max_length"]
                properties[field] = prop
                if spec.get("required"):
                    required.append(field)
            definitions.append({
                "name": name,
                "description": tool["description"],
                "inputSchema": {
                    "type": "object",
                    "properties": properties,
                    "required": sorted(required),
                    "additionalProperties": False,
                },
                "annotations": {
                    "readOnlyHint": tool["read_only"],
                    "destructiveHint": False,
                    "idempotentHint": tool["read_only"],
                    "openWorldHint": False,
                },
                # Non-standard extension: scopes the server operator must
                # have granted before this tool will execute.
                "x-required-scopes": sorted(tool["scopes"]),
            })
        return definitions
