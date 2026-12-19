// The continuous host adds one sibling after the native response. Never
// substitute the answer renderer, trace, reading references or mastery flow.
module.exports = function addChatSources(source) {
  const start = '"use client";';
  const end = '      {events.some(event => event.type === "sources" &&';
  if (!source.startsWith(start) || source.split(end).length !== 2)
    throw Error('Review the native Chat source placement');
  return source.replace(start,start+'\nimport ChatSources from "@camus/continuous/chat-sources.jsx";')
    .replace(end,'      {!isStreaming && <ChatSources snapshot={researchRequestSnapshot} session={sessionId} message={msg.id} trace={msg.trace} events={events} />}\n'+end);
};
