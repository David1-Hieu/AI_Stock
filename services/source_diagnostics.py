"""Safe HTTP evidence preserved across Vnstock and vnstock-oapi wrappers."""


def upstream_status(exc):
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        context = getattr(exc, "context", {})
        candidates = [getattr(exc, "http_status", None)]
        if isinstance(context, dict):
            candidates.append(context.get("http_status"))
        for value in candidates:
            if type(value) is int and 100 <= value <= 599:
                return value
        exc = getattr(exc, "__cause__", None)
    return None


def source_service_notice(exc):
    """Recognize a public maintenance notice, never return raw exception text."""
    import re

    if upstream_status(exc) != 503:
        return None
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        text = getattr(exc, "message", "")
        if isinstance(text, str) and any(term in text.casefold() for term in ("đang nâng cấp", "bảo trì")):
            notice = {"kind": "maintenance"}
            match = re.search(r"(\d{1,2})[h:](\d{2})\s*[-–]\s*(\d{1,2})[h:](\d{2})", text)
            if match:
                first_hour, first_minute, last_hour, last_minute = map(int, match.groups())
                if first_hour < 24 and last_hour < 24 and first_minute < 60 and last_minute < 60:
                    notice["service_window"] = {"start": f"{first_hour:02d}:{first_minute:02d}", "end": f"{last_hour:02d}:{last_minute:02d}"}
            return notice
        exc = getattr(exc, "__cause__", None)
    return None


def service_notice_message(notice, source):
    message = f"{source.upper()} thông báo đang bảo trì hoặc nâng cấp."
    window = notice.get("service_window", {})
    if window:
        message += f" Hãy thử lại trong khung giờ {window['start']}–{window['end']} theo thông báo nguồn."
    else:
        message += " Vui lòng thử lại sau."
    return message


def network_failure_details(exc):
    """Allowlisted diagnostics only: never copy messages, URLs or headers."""
    chain = []
    seen = set()
    transport = None
    tls = False
    known = ("ConnectTimeout", "ReadTimeout", "WriteTimeout", "PoolTimeout",
             "ConnectError", "ReadError", "WriteError", "RemoteProtocolError", "ProxyError")
    while exc is not None and id(exc) not in seen and len(chain) < 8:
        seen.add(id(exc))
        name = type(exc).__name__
        chain.append(name)
        # oapi deliberately raises from None; its message retains the transport
        # class. Inspect it, but export only an exact name from this allowlist.
        message = getattr(exc, "message", "")
        message = message if isinstance(message, str) else ""
        tls = tls or any(term in message.casefold() for term in
                         ("certificate", "certificat", "chứng chỉ", "tls", "ssl"))
        if transport is None:
            transport = next((kind for kind in known if name == kind or kind in message), None)
        exc = getattr(exc, "__cause__", None) or getattr(exc, "__context__", None)
    return {"exception_chain": chain, "transport_error": transport,
            "network_kind": "tls" if tls else "timeout" if transport and transport.endswith("Timeout")
                            else "connection" if transport else "unclassified"}
