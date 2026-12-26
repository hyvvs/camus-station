// Minimal contract used from Next's original React client codec. Native RSC
// bytes are not parsed or rewritten by Camus; mutation result remains unknown.
declare module 'react-server-dom-webpack/client' {
 export function createFromFetch(response: Promise<Response>, options: {callServer: (...args: unknown[])=>never}): Promise<{a: unknown}>;
}
