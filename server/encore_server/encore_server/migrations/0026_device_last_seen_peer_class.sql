-- P3-34: Home and `encore status` say whether a container collapses signed-in visitors behind this server's own address.
--
-- This is deliberately a class, never an address, a prefix, or a stable hash of one. Existing devices have no safe history to infer, so their value stays NULL until a later signed-in request
-- writes a fresh sample alongside `last_seen`.
ALTER TABLE device ADD COLUMN last_seen_peer_class TEXT CHECK (last_seen_peer_class IN ('own', 'other', 'unknown'));
