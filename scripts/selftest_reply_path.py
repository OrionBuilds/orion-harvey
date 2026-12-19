"""Live check of Harvey's reply path, using your own Gmail as the "prospect".

    python ~/harvey/scripts/selftest_reply_path.py          # send one test email to you
    python ~/harvey/scripts/selftest_reply_path.py --done   # afterwards: retire the test contact

1. Run it. Harvey sends ONE real email from his sender (harvey@mail.seanrichard.com) to
   your Gmail. It is a plain test message; the unsubscribe footer is added as usual.
2. Reply to it from your Gmail with anything ("Interested, send more").
3. Within about 5 minutes Harvey should read the reply from s.richard@seanrichard.com,
   file it as a conversation, show it on the OS Harvey page (Replies tab), text you a
   hot-reply alert, and queue a drafted answer in Approvals. Nothing is sent back
   without your approval.
4. Run with --done to stop any further mail to the test contact.
"""

import asyncio
import sys
from datetime import datetime, timezone

from harvey.channels.drain import drain_channel
from harvey.channels.email import EmailChannel
from harvey.config import load_config, load_env
from harvey.integrations.mail_provider import get_mail_provider
from harvey.models.prospect import Prospect
from harvey.state import StateManager

TEST_EMAIL = "test@example.com"


async def main(done: bool) -> None:
    env, config = load_env(), load_config()
    state = StateManager()
    await state.init_db()

    existing = await state.get_prospect_by_email(TEST_EMAIL)
    if done:
        if existing is None:
            print("No test contact found.")
            return
        await state.cancel_pending_outbox_for_prospect(existing.id, reason="selftest_done")
        await state.update_prospect_status(existing.id, "opted_out")
        print("Test contact retired: nothing more will be sent to it.")
        return

    if existing is not None and existing.status == "opted_out":
        print(f"{TEST_EMAIL} was retired with --done; not sending again.")
        return
    if existing is not None:
        pid = existing.id            # re-run: stage a fresh test message to the same contact
    else:
        pid = await state.add_prospect(Prospect(
            first_name="Sean", last_name="Selftest", title="Owner", company="Harvey self-test",
            email=TEST_EMAIL, email_status="verified", status="queued", source="selftest"))
    now = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    item = await state.add_outbox_item(
        prospect_id=pid, to_email=TEST_EMAIL, subject="harvey reply test", send_at=now,
        status="approved", campaign_id=f"selftest-{datetime.now(timezone.utc):%Y%m%d%H%M%S}", step=1,
        kind="reply",   # a one-off message to yourself, not a cold sequence (the cold-outreach gate refuses free mail)
        body=("Hey Sean,\n\nThis is a test of Harvey's reply path. Reply to this message with anything "
              "and I will check that it reaches the OS.\n\nHarvey\nSean Richard's AI assistant"))
    provider = get_mail_provider(config, env)
    sent = await drain_channel(state, EmailChannel(config, provider, state), pacing_enabled=False)
    row = await state.get_outbox_item(item)
    print(f"sent={sent} status={row['status']} error={row.get('error') or '-'}")
    if row["status"] == "sent":
        print(f"Check {TEST_EMAIL}, reply to it, and give Harvey about 5 minutes.")


if __name__ == "__main__":
    asyncio.run(main("--done" in sys.argv))
