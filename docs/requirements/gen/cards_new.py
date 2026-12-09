"""Requirement cards added after the owner's fifth message (D-79), kept in one module so that the area scripts only call them.

SOC-18 to 20 (mute a friend, what a mute does, an allow-list of servers), SRV-12 (how a message reaches a closed app, decision A-4).
The Jam cards JAM-22 to 24 live in req-jam.html (that page is edited by hand).
"""
from gen import *

OWNER5 = "The owner, 9 Dec 2026 (fifth message)"


def soc_cards():
    out = []
    out.append(req("REQ-SOC-18", "A friend can be muted for 5 minutes, an hour or for good", "MUST", "OWNER",
        "A person shall be able to mute a friend for 5 minutes, for an hour, or for good (until they unmute them), because a friend can spam them with invitations.",
        ("MISSING", "(read) the friend's menu in the design offers Remove and Block; no mute exists in the code or the inventory."),
        "From a friend's menu choose Mute: a sheet offers 5 minutes, an hour, for good. Choose 5 minutes; the friend invites to a Jam; no notification is shown; after 5 minutes the next invitation notifies again. Choose for good; restart the app: still muted; Unmute in the list of muted friends ends it.",
        "Walk on two phones + server test of the clock, <code>TC-SOC-18</code>.",
        source=OWNER5 + ': "the ability to mute a friend if they are spammers, mute for 5min, an hour , forever idk man".'))
    out.append(req("REQ-SOC-19", "What a mute does, and where it is kept", "MUST", "PROPOSAL",
        "A mute shall be kept on the server, so that it holds on every device and every client of the person; while it lasts, the muted friend's invitations and notices shall make no sound, notification or badge and shall wait quietly in the person's invitations list, where they expire as they would anyway; the friend shall not be told; a mute shall not end the friendship (that is Remove), hide the person from the friend or stop the friend seeing what the person shares (that is Block).",
        ("MISSING", "(read) nothing exists."),
        "Mute a friend on phone 1; the friend invites; phone 2 of the same person shows no notification either; the invitation is in the list on both; the friend's own screens show no difference from before.",
        "Server rules test + two-phone walk, <code>TC-SOC-19</code>.",
        why="The owner asked to be able to mute (REQ-SOC-18). Keeping it on the server (so it follows the person to a browser or a television later, D-79), letting the invitation wait rather than vanish, not telling the friend, and the line between mute, Remove and Block are the advisor's. WhatsApp mutes for 8 hours, 1 week or always and keeps the messages (<a href=\"08-research.html#R-18\">R-18</a>); Discord has a duration list (<a href=\"08-research.html#R-19\">R-19</a>): the owner's three durations are used and no other is added."))
    out.append(req("REQ-SOC-20", "A Host can allow only chosen servers", "COULD", "PROPOSAL",
        "A Host who has switched connections between servers on (REQ-SOC-12) shall be able to restrict them to a list of servers they name, and to see which servers their people are connected to.",
        ("MISSING", "(read) the design of <code>docs/13</code> section 4 has an on-off switch only."),
        "With a list of one server: a friend request from a server not on the list is refused with a sentence; one from the listed server goes through; removing a server from the list cuts its friendships at once.",
        "Test (two-server rig + a third server).",
        why="Funkwhale, which federates music servers, gives its admins an on-off switch and an allow-list (<a href=\"08-research.html#R-09\">R-09</a>). A Host who wants friends across servers but not with the world needs the list; whether it is wanted at all is for the owner to say, hence COULD."))
    return "".join(out)


def srv_cards():
    out = []
    out.append(req("REQ-SRV-12", "A message can reach a closed app without exposing its content", "SHOULD", "PROPOSAL",
        "A person's own server shall be able to wake a closed app to say that something is waiting (a Jam invitation, a friend request), carrying no names, titles or other content; the app shall then fetch what is waiting from its own server; the way of waking is decision A-4; the server shall store only what waking needs (a registration for the device, never an address of the phone: the P3-34 convention).",
        ("MISSING", "(read) <code>notifications.py</code> only lists notices to be fetched; <code>docs/23</code> section 4 says there is no push service by design and that an invitation waits until the app is opened; self-hosted UnifiedPush is listed there as Later."),
        "Close the app on phone B; trigger an invitation: B shows the notification within a time set by measurement M-12 (no figure exists yet, so none is promised here); a capture of what leaves the server for the wake shows no name and no title; with the Host's switch off nothing is sent.",
        "Test (server) + two-phone walk + a capture of the wake message, <code>TC-SRV-12</code>.",
        why="The owner wants an invitation notification when the app is closed (REQ-JAM-22), which <code>docs/23</code> section 4 and ADR-R44 ruled out (\"no central service, by design\"). Home Assistant says push is the one feature that sends content outside the user's instance and offers a connection of its own as the alternative (<a href=\"08-research.html#R-13\">R-13</a>); UnifiedPush needs a second app (<a href=\"08-research.html#R-12\">R-12</a>). Waking with no content and fetching from the person's own server keeps what the design protects. <strong>Which wake route is used is the owner's decision (A-4), because one of them is a service the project runs.</strong>"))
    return "".join(out)


A4 = [
    "A-4",
    "How a closed app is woken for a Jam invitation (REQ-SRV-12, REQ-JAM-22)",
    "(a) <strong>A small relay the project runs</strong>: each server posts a content-free wake to it and it forwards to Google's push (and Apple's later); the invitation still travels only between the two servers and the phone. Works for a stranger with nothing extra installed, instantly. <em>Costs:</em> the project runs a public service (money, uptime, abuse), depends on Google, and it breaks the written rule \"no central service, by design\" (<code>docs/23</code> section 4). "
    "(b) <strong>UnifiedPush</strong>: a distributor app (for example ntfy) on the phone and a push server of the Host's choice. <em>Costs:</em> a second app and setup, so only for people who want it; no project service. "
    "(c) <strong>The app keeps its own connection open</strong> (a standing notification). <em>Costs:</em> battery, and several phone makers stop such apps. "
    "(d) <strong>A periodic check</strong> (today's background job). <em>Costs:</em> minutes to hours late: an invitation arrives after the Jam. "
    "<strong>Advisor's pick (yours to overrule):</strong> (a) as the default, designed so that the relay's address is a setting, a Host can run their own or switch it off, and (b) and (c) are the fallbacks; (d) stays as the safety net. If you will not have a service run by the project, the honest answer is (b) plus (c) and a note that some phones will be late.",
    "The owner",
]
