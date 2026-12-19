"""LinkedIn turned off (Sean runs LinkedIn through Marblism): Harvey never queues LinkedIn work."""

import asyncio
from types import SimpleNamespace

from harvey.agents import handler as handler_mod


class _State:
    def __init__(self):
        self.added = []

    async def add_outbox_item(self, **kw):
        self.added.append(kw)
        return "id1"

    async def log_action(self, **kw):
        return None


def _call(enabled, mode):
    state = _State()
    me = SimpleNamespace(
        config=SimpleNamespace(channels=SimpleNamespace(linkedin=SimpleNamespace(enabled=enabled, mode=mode, require_approval=True))),
        state=state,
    )
    prospect = SimpleNamespace(id="p1", linkedin_url="https://linkedin.com/in/x", full_name=lambda: "Pat X")
    convo = SimpleNamespace(id="c1")
    cls = next(v for v in vars(handler_mod).values() if isinstance(v, type) and hasattr(v, "_queue_linkedin_reply"))
    asyncio.run(cls._queue_linkedin_reply(me, "hi", prospect, convo, {"thread_ref": "t"}, "question"))
    return state.added


def test_linkedin_reply_is_not_queued_when_linkedin_is_off():
    assert _call(False, "off") == []
    assert _call(True, "off") == []
    assert _call(False, "assist") == []


def test_linkedin_reply_still_queues_when_linkedin_is_on():
    added = _call(True, "assist")
    assert len(added) == 1 and added[0]["channel"] == "linkedin" and added[0]["status"] == "pending_review"
