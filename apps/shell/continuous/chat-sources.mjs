// Use only the engine's structured retrieval events, never model prose, links
// or raw filesystem paths. Native page indices start at zero.
const relative = value => typeof value === 'string' && value.trim() &&
  !/[\\:\u0000-\u001f\u007f]/.test(value) && value.split('/').every(part => part && part !== '.' && part !== '..');

export function retrievedPages(events, selected) {
  const found = new Map();
  if (!Array.isArray(events) || !Array.isArray(selected)) return [];
  for (const event of events) {
    if (event?.type !== 'sources' || !Array.isArray(event.metadata?.sources)) continue;
    for (const item of event.metadata.sources) {
      if (item?.type !== 'rag' || item.presentation || item.error_type || item.needs_reindex) continue;
      const {kb_name:kb, document_key:file, source_digest:digest, page_index:index} = item;
      if (!selected.includes(kb) || !relative(kb) || kb.includes('/') ||
          !relative(file) || !/\.pdf$/i.test(file) || typeof digest !== 'string' ||
          !/^[a-f0-9]{64}$/.test(digest) || !Number.isSafeInteger(index) || index < 0 || index === Number.MAX_SAFE_INTEGER) continue;
      const number = index + 1;
      const key = JSON.stringify([kb,file,digest,number]);
      if (found.has(key)) continue;
      const params = new URLSearchParams({source_path:file, source_hash:digest, page:String(number)});
      const url = '/api/knowledge-bases/'+encodeURIComponent(kb)+'/source-page?'+params;
      const text = typeof item.evidence_text === 'string' ? item.evidence_text.trim() : '';
      found.set(key, {key,kb,file,name:file.split('/').pop(),number,digest,url,
        excerpt:text.length > 420 ? text.slice(0,420)+'…' : text});
    }
  }
  return [...found.values()];
}

// Session summaries omit the original passages. Read the correct turn only on
// demand. Retain the small page records, never cache the whole conversation.
export async function savedPages({session, message, turn, selected, request, signal}) {
  if (!session || !relative(session) || session.includes('/') || !Number.isSafeInteger(message) ||
      message <= 0 || !turn) throw Error('Missing turn');
  const path = '/api/sessions/'+encodeURIComponent(session)+'/messages/'+message+'/events';
  const pages = new Map();
  let after = 0;
  for (;;) {
    const response = await request(path+'?after_seq='+after+'&limit=200',signal);
    if (!response.ok) throw Error('Trace unavailable');
    const trace = await response.json();
    if (trace.session_id !== session || trace.message_id !== message || trace.turn_id !== turn ||
        !Array.isArray(trace.events)) throw Error('Trace changed');
    for (const page of retrievedPages(trace.events,selected)) {
      if (!pages.has(page.key)) pages.set(page.key,page);
    }
    if (trace.complete) return [...pages.values()];
    if (!Number.isSafeInteger(trace.next_seq) || trace.next_seq <= after ||
        trace.next_seq > trace.last_seq) throw Error('Incomplete trace');
    after = trace.next_seq;
  }
}
