// Match the native transcript's cancellation status, without inspecting content.
export function isStoppedTurn(events, streaming) {
  return !streaming && events.some(event =>
    (event.type === "done" || event.type === "error") &&
    event.metadata?.status === "cancelled");
}
