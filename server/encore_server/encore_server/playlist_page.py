"""The page a playlist's invitation link opens in a browser (N-56).

The link is `https://<server>/encore/playlist/<code>?id=<server key>`. As a Jam's link (`jam_page.py`), **it looks nothing up**: every code of the right
shape gets the same page, which names neither the playlist nor whether the link still works, so there is nothing to guess against and a chat app that
fetches the address for a preview learns nothing. Public, with the invitation page's headers and shell.
"""

from __future__ import annotations

import html
import re

from . import join_page

#: A code as `accounts.new_code` shows it (three groups of four), typed in either case.
CODE_SHAPE = re.compile(r"[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}", re.IGNORECASE | re.ASCII)

NOT_A_LINK_PAGE = join_page.shell(
    "This link did not open",
    "<h2>This link did not open</h2><p>It is not a whole playlist link of this server. Ask for it again.</p>",
)


def link_page(*, server_name: str, code: str, key: str, origin: tuple[str, str] | None) -> str:
    """The page for a whole link; the caller has checked the shape of `code` and that `key` is this server's own. Every value is escaped here, once."""
    name = html.escape(server_name or "this server")
    parts = [f"<h2>A playlist on {name}</h2>", "<p>This is an invitation to a playlist you can add songs to, in Encore.</p>"]
    if origin is None:
        parts.append("<p>Copy the link you were sent and paste it in Encore: Library, the + button, Join a playlist.</p>")
    else:
        proto, host = origin
        path = f"/encore/playlist/{code}?id={key}"
        intent = f"intent://{host}{path}#Intent;scheme={proto};package={join_page.APP_PACKAGE};end"
        parts.append(f'<p><a class="btn" href="{html.escape(intent, quote=True)}">Open in Encore</a></p>')
        parts.append(
            "<p>Or copy this link and paste it in Encore: Library, the + button, Join a playlist.</p>"
            f'<p class="box">{html.escape(f"{proto}://{host}{path}")}</p>'
        )
    parts.append(
        f"<p>To join you need an account on {name}. If you have none, ask whoever sent you this link for an invitation.</p>"
    )
    return join_page.shell(f"A playlist on {server_name or 'this server'}", "".join(parts))
