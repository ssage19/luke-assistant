"""Today's "Getting set up" card (1.3.1, roadmap item 34): Phone · Calendar · Email · Phone notifications, each done or
not, read from what Luke already keeps. GET /connect/checklist (luke_connect.page_get). Read-only; nothing is asked
of any service. Whether the user put the card away is the page's (localStorage luke.setupHidden).

    state() -> {ok, items: [{id, done}], done, total, all_done}
"""

ORDER = ("phone", "calendar", "email", "push")


def _phone():
    """-> (phones paired, phones with notifications on). (0, 0) when the phone side is not running or not readable."""
    try:
        import luke_phone
        devs = luke_phone.devices_public()
    except Exception:  # noqa: BLE001
        return 0, 0
    return len(devs), sum(1 for d in devs if d.get("push"))


def _kinds():
    try:
        import luke_connect
        return {c.get("kind") for c in luke_connect.conns()}
    except Exception:  # noqa: BLE001
        return set()


def state():
    phones, pushes = _phone()
    kinds = _kinds()
    done = {"phone": phones > 0, "calendar": "calendar" in kinds, "email": "mail" in kinds, "push": pushes > 0}
    items = [{"id": k, "done": done[k]} for k in ORDER]
    n = sum(1 for x in items if x["done"])
    return {"ok": True, "items": items, "done": n, "total": len(items), "all_done": n == len(items)}
