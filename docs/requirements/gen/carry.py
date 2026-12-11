from gen import *


def C(rid, title, prio, stmt, state, today, accept, verify, source, why=None, reuse=None, src="CARRIED"):
    """A card for something that is already specified (inventory, docs) and kept: CARRIED, with where it was specified."""
    return req(rid, title, prio, src, stmt, (state, today), accept, verify, source=source if src != "PROPOSAL" else None, why=why, reuse=reuse)


def P(rid, title, prio, stmt, state, today, accept, verify, why, reuse=None):
    return req(rid, title, prio, "PROPOSAL", stmt, (state, today), accept, verify, why=why, reuse=reuse)


def O(rid, title, prio, stmt, state, today, accept, verify, source, reuse=None):
    return req(rid, title, prio, "OWNER", stmt, (state, today), accept, verify, source=source, reuse=reuse)


BUILT = "(read) the file exists and its controls are listed below; the inventory calls the screen built; not walked."
