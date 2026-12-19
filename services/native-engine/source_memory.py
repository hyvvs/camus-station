"""One read-only chat projection for Memory in the API and independent workers."""
from contextlib import closing
import sqlite3


def _visibility(db):
    columns = {r[1] for r in db.execute("PRAGMA table_info(messages)")}
    if "metadata_json" not in columns:
        return "1"  # Pre-marker databases.
    return """CASE WHEN metadata_json IS NULL OR metadata_json='' THEN 1
                   WHEN json_valid(metadata_json) THEN
                       json_type(metadata_json)='object' AND
                       json_type(metadata_json, '$.camus_source_turn') IS NULL
                   ELSE 0 END"""


def _entities(db, adapters, qualifier, stamps):
    # Read labels, stamps and optionally bodies from one stable snapshot.
    # A title can be derived from a question. Never pass it through for a
    # mixed chat. A source-only chat must not create even an empty L2 input.
    db.execute("BEGIN")
    visible = _visibility(db)
    sessions = db.execute(f"""
        WITH history AS (
            SELECT session_id, id, {visible} AS allowed,
                   ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY created_at DESC, id DESC) AS rn
            FROM messages
        ), summary AS (
            SELECT session_id, MAX(CASE WHEN rn=1 THEN id END) AS last_id,
                   MIN(allowed) AS public, SUM(allowed) AS total
            FROM history GROUP BY session_id
        )
        SELECT s.id, CASE WHEN COALESCE(h.public,1) THEN s.title ELSE 'Chat' END,
               s.updated_at, COALESCE(h.last_id,0), COALESCE(h.total,0)
        FROM sessions s LEFT JOIN summary h ON h.session_id=s.id
        WHERE h.total IS NULL OR h.total>0
        ORDER BY s.updated_at DESC""")
    for sid, title, updated, last, count in sessions:
        fields = dict(id=qualifier+sid, label=title or sid, ts=adapters._iso(updated),
                      fingerprint=adapters._sha1(last, updated))
        if stamps:
            yield adapters.EntityStamp(**fields)
            continue
        rows = db.execute(f"""SELECT role,content FROM messages
            WHERE session_id=? AND ({visible}) ORDER BY created_at,id""", (sid,))
        blocks = [f"### {role}\n{body.strip()}" for role, body in rows if body and body.strip()]
        meta = {"session_id":sid, "message_count":count}
        if qualifier:
            meta["workspace_id"] = qualifier.removeprefix("ws:").removesuffix(":")
        yield adapters.Entity(**fields, content="\n\n".join(blocks), metadata=meta)


def memory_chats(adapters, *, stamps=False):
    result = []
    for qualifier, path in adapters._iter_chat_dbs():
        if not path.exists():
            continue
        try:
            with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
                rows = list(_entities(db, adapters, qualifier, stamps))
            result.extend(rows)
        except sqlite3.Error:
            adapters.logger.warning("Skipping an unavailable Chat memory snapshot")
    return result


def install(adapters):
    # Direct imports, public dispatch and background probes share one policy.
    def read_chat_entities():
        return memory_chats(adapters)

    def probe_chat_entities():
        return memory_chats(adapters, stamps=True)

    adapters.read_chat_entities = adapters._READERS["chat"] = read_chat_entities
    adapters.probe_chat_entities = adapters._PROBES["chat"] = probe_chat_entities
