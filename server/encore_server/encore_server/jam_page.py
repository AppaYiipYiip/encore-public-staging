"""The page a Jam link opens in a browser (docs/tasks/P4-full-feature-set.md "P4-02 · The lobby: a share link and a QR code").

A Jam's link is `https://<server>/encore/jam/<code>?id=<server key>`. The app reads such a link itself; a phone that opens it in the browser instead (a link to an arbitrary
self-hosted address cannot be verified for the app, so Android 12 and later opens the browser) gets this page, which says what the link is and how to open it in Encore.

**It looks nothing up.** Every code of the right shape gets the same page, whether a Jam answers to it or not: there is nothing to guess against, and a chat app that fetches the
address for a preview learns and uses up nothing. So the page says nothing about the Jam, not even whether it is still on: Encore says that when the person presses Join.
Public like the invitation page (`join_page.py`), with the same headers and the same shell.
"""

from __future__ import annotations

import html
import re

from . import join_page
from .setup_code import ALPHABET

#: A Jam code as it is shown (`jam_store.new_code`): two groups of five of the code alphabet, in either case. ASCII: without it "ignore case" also takes look-alike letters.
CODE_SHAPE = re.compile(rf"[{ALPHABET}]{{5}}-[{ALPHABET}]{{5}}", re.IGNORECASE | re.ASCII)

#: The server key a Jam link carries (`identity.server_id_for`). The app takes no Jam link without it: the key is how it knows whose Jam this is.
KEY_SHAPE = re.compile(r"[a-z2-7]{26}")

#: One page for every address that is not a whole Jam link. A constant: it names nothing.
NOT_A_LINK_PAGE = join_page.shell(
    "This link did not open",
    "<h2>This link did not open</h2><p>It is not a whole Jam link. Ask for it again.</p>",
)


def link_page(*, server_name: str, code: str, key: str, origin: tuple[str, str] | None) -> str:
    """The page for a whole Jam link; the caller has checked the shapes of `code` and `key`. Every value from a setting or the request is escaped here, once."""
    name = html.escape(server_name or "this server")
    parts = [f"<h2>A Jam on {name}</h2>", "<p>This is a link to a Jam: listening together in Encore.</p>"]
    if origin is None:
        parts.append('<p>Copy the link you were sent and paste it in Encore, in the "Jam code" box.</p>')
    else:
        proto, host = origin
        path = f"/encore/jam/{code}?id={key}"
        intent = f"intent://{host}{path}#Intent;scheme={proto};package={join_page.APP_PACKAGE};end"
        parts.append(f'<p><a class="btn" href="{html.escape(intent, quote=True)}">Open in Encore</a></p>')
        parts.append(
            '<p>Or copy this link and paste it in Encore, in the "Jam code" box:</p>'
            f'<p class="box">{html.escape(f"{proto}://{host}{path}")}</p>'
        )
    parts.append(
        f"<p>To join you need an account on {name}. If you have none, ask whoever sent you this link for an invitation.</p>"
    )
    parts.append('<p class="muted">This page cannot tell whether the Jam is still on. Encore says so when you press Join.</p>')
    return join_page.shell(f"A Jam on {server_name or 'this server'}", "".join(parts))
