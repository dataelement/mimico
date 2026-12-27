"""Small JSON schema contract shared by the native model and editable loop."""

import jsonschema

from .assets import SLUG

SDK_HELP = (
    "In Bash Python and agent-invoked tools, use 'from mimico import tools', "
    "tools.list(), tools.describe(name), tools.call(name, args). "
    "Use catalog names without ext_, core.* for host actions. "
    "Installation probes run offline. Handle the probe without calling tools."
)


def spec(name, description, /, **params):
    fields = {}
    required = []
    for k, v in params.items():
        if isinstance(v, dict):
            fields[k] = v
            required.append(k)
            continue
        if not v.endswith("?"):
            required.append(k)
        v = v.rstrip("?")
        if "|" in v:
            fields[k] = {"type": "string", "enum": v.split("|")}
        else:
            fields[k] = {"type": v}
    return dict(
        type="function",
        function=dict(
            name=name,
            description=description,
            parameters=dict(
                type="object",
                properties=fields,
                required=required,
                additionalProperties=False,
            ),
        ),
    )


def schema(agent, team, catalog):
    items = [
        spec(
            "bash",
            "Run a shell command in isolated /work with Python 3. No internet. "
            + SDK_HELP,
            command="string",
        ),
        spec(
            "set_wakeup",
            "Set the next alarm in seconds, then finish the activity with text.",
            seconds="integer",
            reason="string",
        ),
        spec(
            "source",
            "Read versioned source. Your own agent loop is runtime-" + agent + ".",
            name="string",
        ),
        spec(
            "install",
            "Publish or replace a program. code=Python3 stdin JSON to stdout JSON, including static apps. probe defaults to {}. For app supply either inline html or html_file (a UTF-8 page in bash /work, snapshotted on publish). Inline JS can await window.mimico.call(object). runtime: edit your own source, validated with a wake packet. "
            + SDK_HELP,
            name={"type": "string", "pattern": SLUG.pattern},
            kind="tool|app|runtime",
            title="string",
            description="string",
            code="string",
            html="string?",
            html_file="string?",
            probe="object?",
        ),
        spec("restore", "Restore a program version by id.", version="integer"),
    ]
    if agent == "root":
        items.append(
            spec(
                "goal",
                "Add a subgoal (title), or complete an existing goal (id and result).",
                title="string?",
                id="integer?",
                result="string?",
            )
        )
        contact = spec(
            "contact_human",
            "Send a note or question to the human. Replies arrive as feedback.",
            text=dict(type="string", pattern=r"\S", maxLength=16000),
        )
        expression = spec(
            "express",
            "Show a short thought for 40s. Optional animation: 2–8 monochrome "
            "12x12 frames, 36 hex digits each, 3 per row, MSB at top left.",
            text=dict(type="string", pattern=r"\S", maxLength=80),
        )
        expression["function"]["parameters"]["properties"]["frames"] = dict(
            type="array",
            minItems=2,
            maxItems=8,
            items=dict(type="string", pattern="^[0-9a-fA-F]{36}$", maxLength=36),
        )
        items += [contact, expression]
    # Typed adapters use the provider's native schema. Keep arbitrary JSON
    # payloads on the shared invoke tool for existing programs.
    for cap in catalog:
        if cap.get("parameters"):
            items.append(
                dict(
                    type="function",
                    function=dict(
                        name="ext_" + cap["name"],
                        description=cap["description"],
                        parameters=cap["parameters"],
                    ),
                )
            )
    catalog = [cap for cap in catalog if not cap.get("parameters")]
    if catalog:
        items.append(
            spec(
                "invoke",
                "Execute capability with JSON input. "
                + "; ".join(x["name"] + ": " + x["description"] for x in catalog),
                name=dict(type="string", enum=[cap["name"] for cap in catalog]),
                payload="object",
            )
        )
    if team:
        items += [
            spec(
                "spawn",
                "Create an agent. native runs here. External jobs require a connected device.",
                name="string",
                task="string",
                runtime="native|codex|claude|deepseek-harness",
                template="string?",
            ),
            spec("agents", "List agent status, IDs and latest results."),
            spec(
                "message",
                "Send an internal message, waking recipient.",
                agent="string",
                text="string",
            ),
            spec(
                "share",
                'Grant or withdraw tool/app access. agent "*" means everyone.',
                name="string",
                agent="string",
                grant="boolean",
            ),
            spec(
                "stop", "Stop a child agent and request cancellation.", agent="string"
            ),
        ]
    return items


def check(items, name, args):
    # Older saved loops still emit spawn(seed=...). Only advertise template.
    if name == "spawn" and isinstance(args, dict) and "seed" in args:
        args = args.copy()
        if "template" in args and args["template"] != args["seed"]:
            raise ValueError("模板参数不一致")
        args["template"] = args.pop("seed")
    for item in items:
        if name == item["function"]["name"]:
            return validate(item["function"]["parameters"], args)
    raise ValueError("Tool unavailable: " + str(name)[:120])


def validate(parameters, args):
    try:
        jsonschema.Draft202012Validator(parameters).validate(args)
    except jsonschema.ValidationError as e:
        raise ValueError(e.message[:300]) from None
