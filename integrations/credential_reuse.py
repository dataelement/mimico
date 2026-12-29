"""Host-only references to owner-supplied credentials for fixed HTTPS tools."""

from dataclasses import dataclass, field
from urllib.parse import urlsplit

from mimico.egress import public_hostname


def service_policy(reuse, fields):
    """Trusted extensions may opt into GET on exactly one public host."""
    host, headers = reuse.get("host"), reuse.get("headers")
    if (
        set(reuse) != {"host", "headers"}
        or not isinstance(host, str)
        or not public_hostname(host)
        or not isinstance(headers, dict)
        or headers.keys() != fields.keys()
        or not all(isinstance(h, str) and h.isascii() for h in headers.values())
        or len({h.lower() for h in headers.values()}) != len(headers)
    ):
        raise ValueError("Invalid credential reuse policy")
    return {"host": host, "headers": dict(headers)}


def _headers(spec):
    return {f["header"].lower(): f["scheme"] for f in spec["fields"]}


@dataclass(frozen=True)
class Credential:
    label: str
    binding: dict
    values: dict = field(repr=False)

    def for_request(self, spec):
        return {f["header"]: self.values[f["header"].lower()] for f in spec["fields"]}


def match(spec, identifier, active, services):
    """Resolve an original source under the connections lock on review and use.

    The binding pins the source definition and the owner's key generation.
    Legacy vault records have no generation until first replacement.
    A reference cannot itself be a source.
    """
    if "fields" not in spec or not isinstance(identifier, str):
        return None
    host = urlsplit(spec["url"]).hostname
    if identifier.startswith("tool/"):
        name = identifier[5:]
        source = active.get(name)
        if not source or "fields" not in source or name == spec["name"]:
            return None
        original = source["spec"]
        if urlsplit(original["url"]).hostname != host or _headers(original) != _headers(
            spec
        ):
            return None
        return Credential(
            name,
            {"spec": original, "generation": source.get("generation")},
            {h.lower(): value for h, value in source["fields"].items()},
        )
    if identifier in services and spec["method"] == "GET":
        public, policy, connected, record = services[identifier]
        headers = policy["headers"]
        if (
            host == policy["host"]
            and _headers(spec) == {h.lower(): "raw" for h in headers.values()}
            and connected()
        ):
            return Credential(
                public["name"],
                {
                    "host": public["host"],
                    "policy": policy,
                    "generation": record.get("generation"),
                },
                {h.lower(): record["fields"][k] for k, h in headers.items()},
            )
    return None
