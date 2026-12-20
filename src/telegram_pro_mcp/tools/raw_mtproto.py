"""Universal Raw MTProto Engine — access 1,000+ official Telegram TL methods directly."""

from __future__ import annotations

import inspect
from typing import Any

from telethon.tl import TLObject, TLRequest, functions, types
from telethon.utils import get_input_channel, get_input_user, get_peer_id

from ..client import ClientManager
from ..compat import MCPServer
from ..helpers import format_error, ok_json, resolve_entity

_TL_NAMESPACES = frozenset(
    {
        "account",
        "auth",
        "bots",
        "channels",
        "chatlists",
        "contacts",
        "folders",
        "help",
        "langpack",
        "messages",
        "payments",
        "phone",
        "photos",
        "premium",
        "stats",
        "stickers",
        "stories",
        "updates",
        "users",
    }
)

_INT64_PARAM_NAMES = frozenset(
    {"document_id", "background_emoji_id", "icon_emoji_id", "custom_emoji_id", "hash", "access_hash"}
)


def _iter_tl_methods() -> list[tuple[str, type]]:
    found: list[tuple[str, type]] = []
    for ns in sorted(_TL_NAMESPACES):
        mod = getattr(functions, ns, None)
        if mod is None:
            continue
        for name, obj in inspect.getmembers(mod, inspect.isclass):
            if name.endswith("Request") and issubclass(obj, TLRequest):
                found.append((f"{ns}.{name}", obj))
    return found


def _coerce_int_if_numeric(val: Any) -> Any:
    if isinstance(val, str) and val.lstrip("-").isdigit():
        return int(val)
    return val


def _build_tl_type(value: Any) -> Any:
    """Recursively construct Telethon TL types from dicts containing {'_': 'TypeName', ...}."""
    if isinstance(value, list):
        return [_build_tl_type(v) for v in value]
    if isinstance(value, dict) and "_" in value:
        type_name = value["_"]
        cls = getattr(types, type_name, None)
        if cls is None or not (inspect.isclass(cls) and issubclass(cls, TLObject)):
            raise ValueError(f"Unknown or invalid Telethon TL type: '{type_name}'")
        kwargs: dict[str, Any] = {}
        sig_params = inspect.signature(cls.__init__).parameters
        for k, v in value.items():
            if k == "_":
                continue
            built = _build_tl_type(v)
            ann = str(sig_params[k].annotation) if k in sig_params else ""
            if k in _INT64_PARAM_NAMES or ("int" in ann and "str" not in ann):
                built = _coerce_int_if_numeric(built)
            kwargs[k] = built
        return cls(**kwargs)
    return value


def register(mcp: MCPServer, manager: ClientManager) -> None:
    @mcp.tool()
    async def mtproto_search_methods(
        query: str,
        limit: int = 25,
    ) -> str:
        """Search Telegram's 1,000+ official MTProto TL methods and inspect their exact parameters.

        Example queries: 'story', 'UpdateColor', 'JoinRequest', 'Boost', 'WallPaper', 'Forum'.
        """
        try:
            q = query.strip().lower()
            matches: list[dict[str, Any]] = []
            for full_name, cls in _iter_tl_methods():
                if q in full_name.lower():
                    sig = inspect.signature(cls.__init__)
                    params = [
                        {
                            "name": p.name,
                            "required": p.default is inspect.Parameter.empty,
                            "default": None
                            if p.default is inspect.Parameter.empty
                            else repr(p.default),
                        }
                        for p in sig.parameters.values()
                        if p.name != "self"
                    ]
                    matches.append({"method": full_name, "params": params})
                    if len(matches) >= limit:
                        break
            return ok_json(query=query, count=len(matches), methods=matches)
        except Exception as exc:
            return format_error(exc)

    @mcp.tool()
    async def mtproto_invoke(
        method: str,
        params: dict[str, Any] | None = None,
        account: str | None = None,
    ) -> str:
        """Invoke ANY official Telegram MTProto TL Request directly (universal zero-limit engine).

        Args:
            method: Full Telethon request path, e.g. 'channels.UpdateColorRequest' or 'stories.GetAllStoriesRequest'.
            params: Dictionary of arguments. Peer/channel/user parameters (detected from the TL schema)
                    are automatically resolved to InputPeer/InputChannel/InputUser. Nested TL objects can
                    be passed as {"_": "TypeName", ...}, and 64-bit IDs may be passed as strings.
            account: Optional account alias.
        """
        try:
            manager.config.ensure_raw_mtproto_allowed()

            if "." not in method:
                raise ValueError(
                    "method must be formatted as 'namespace.RequestName', e.g. 'stories.GetAllStoriesRequest'."
                )
            ns, req_name = method.split(".", 1)
            if ns not in _TL_NAMESPACES:
                raise ValueError(f"Unknown or disallowed MTProto namespace: '{ns}'")
            mod = getattr(functions, ns, None)
            req_cls = getattr(mod, req_name, None) if mod is not None else None
            if req_cls is None or not (inspect.isclass(req_cls) and issubclass(req_cls, TLRequest)):
                raise ValueError(f"Unknown or invalid MTProto TLRequest: '{method}'")

            is_read = req_name.startswith(("Get", "Check", "Resolve", "Search", "Load"))
            if not is_read:
                manager.config.ensure_write_allowed(f"mtproto_invoke:{method}")

            client = await manager.get_client(account)
            sig_params = inspect.signature(req_cls.__init__).parameters
            raw_params = dict(params or {})
            built_params: dict[str, Any] = {}

            for key, val in raw_params.items():
                ann = str(sig_params[key].annotation) if key in sig_params else ""
                wants_peer = any(t in ann for t in ("InputPeer", "InputChannel", "InputUser"))

                if wants_peer and isinstance(val, (int, str)):
                    entity = await resolve_entity(client, val)
                    if not is_read:
                        manager.config.ensure_chat_allowed(get_peer_id(entity))
                    inp = await client.get_input_entity(entity)
                    if "InputChannel" in ann and "InputPeer" not in ann:
                        built_params[key] = get_input_channel(inp)
                    elif "InputUser" in ann and "InputPeer" not in ann:
                        built_params[key] = get_input_user(inp)
                    else:
                        built_params[key] = inp
                else:
                    built = _build_tl_type(val)
                    if key in _INT64_PARAM_NAMES or ("int" in ann and "str" not in ann):
                        built = _coerce_int_if_numeric(built)
                    built_params[key] = built

            request_obj = req_cls(**built_params)
            result = await client(request_obj)
            return ok_json(method=method, result=result)
        except Exception as exc:
            return format_error(exc)
