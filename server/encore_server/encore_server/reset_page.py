"""The page a password link opens in a browser (docs/design W-10, docs/32 AC-6): a new password, typed twice, and nothing else.

**Public on the internet** like the invitation page (`join_page.py`), whose shell and headers it uses, and with one difference: it may send its own
form. **One identical page for every dead link** (used, expired, replaced, of a locked account, unknown, malformed). A live link gets the form;
looking spends nothing. It names no person, has no script, and the form posts to its own address.
"""

from __future__ import annotations

import html

from . import join_page

HEADERS = {
    **join_page.HEADERS,
    "Content-Security-Policy": join_page.HEADERS["Content-Security-Policy"].replace("form-action 'none'", "form-action 'self'"),
}

#: A constant, so it is byte for byte the same whatever was asked.
DEAD_PAGE = join_page.shell(
    "This link did not open",
    "<h2>This link did not open</h2><p>That link is not valid any more. Ask for a new one.</p>"
    "<p>If you have just saved a new password here, sign in with it.</p>",
)

DONE_PAGE = join_page.shell(
    "Your password is changed",
    "<h2>Done</h2><p>Your password is changed and your devices are signed out. Open Encore and sign in with your new password.</p>",
)


def _field(name: str, label: str) -> str:
    return (
        f'<p><label for="{name}">{label}</label><br><input type="password" id="{name}" name="{name}" '
        'autocomplete="new-password" minlength="8" maxlength="128" required></p>'
    )


def form_page(server_name: str, problem: str | None = None) -> str:
    """The two boxes; [problem] is a fixed sentence of the server's own, shown above them after an attempt."""
    name = html.escape(server_name or "this server")
    said = f'<p role="alert"><strong>{html.escape(problem)}</strong></p>' if problem else ""
    return join_page.shell(
        "Choose a new password",
        f'<p class="muted">{name}</p><h2>Choose a new password</h2><p>All your devices are signed out when you save a new one.</p>'
        + said
        + '<form method="post">'
        + _field("password", "New password")
        + '<p class="muted">At least 8 characters.</p>'
        + _field("again", "Once more")
        + '<p><button class="btn" type="submit">Save the new password</button></p></form>',
    )
