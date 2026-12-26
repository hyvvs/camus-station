// HTTP/1.1 can queue Settings behind four media responses plus the board
// and calendar feeds. Only the calendar is safe to reconnect here. Its first
// event ALWAYS supplies the current revision, including changes while away.
const calendarPath = '/native/tutor/api/calendar/stream';
const settings = /^\/(?:api\/model-config|native\/tutor\/api\/settings|gateway\/(?:auth\/(?:csrf|mode)|workspace\/open|connections|settings|chatgpt))(?:\/|$)/;
const media = /^\/api\/(?:generate\/(?:tts|image|video)|transcription)\/?$/;

export function reserveSettingsConnection(browser) {
  const Source = browser.EventSource;
  const protocol = browser.performance?.getEntriesByType?.('navigation')[0]?.nextHopProtocol;
  if (!Source || !browser.fetch || /^(h2|h3)/.test(protocol)) return;
  const feeds = new Set();
  let activeMedia = 0;

  function localPath(input) {
    try {
      const raw = typeof input === 'string' ? input : input instanceof URL ? input.href : input?.url;
      if (!raw) return '';
      const url = new URL(raw, browser.location.href);
      return url.origin === browser.location.origin ? url.pathname : '';
    } catch { return ''; }
  }

  class Calendar extends Source {
    constructor(...args) {
      super(...args);
      feeds.add(this);
    }

    get readyState() {
      if (this.timer) return Source.CONNECTING;
      return this.next ? this.next.readyState : super.readyState;
    }

    yieldConnection() {
      if (this.readyState !== Source.OPEN) return;
      if (this.next) this.next.close();
      else super.close();
      this.timer = browser.setTimeout(() => {
        this.timer = null;
        if (!feeds.has(this)) return;
        const next = new Source(this.url, {withCredentials: this.withCredentials});
        this.next = next;
        const forward = event => {
          if (this.next !== next) return;
          const copy = event.type === 'message'
            ? new MessageEvent('message', {data:event.data, origin:event.origin, lastEventId:event.lastEventId})
            : new Event(event.type);
          this.dispatchEvent(copy);
        };
        next.onopen = next.onerror = next.onmessage = forward;
      }, 250);
    }

    close() {
      feeds.delete(this);
      browser.clearTimeout(this.timer);
      this.timer = null;
      this.next?.close();
      this.next = null;
      super.close();
    }
  }

  browser.EventSource = new Proxy(Source, {
    construct(target, args, ctor) {
      if (ctor === browser.EventSource && localPath(args[0]) === calendarPath) return new Calendar(...args);
      return Reflect.construct(target, args, ctor);
    }
  });

  browser.fetch = new Proxy(browser.fetch, {
    apply(target, receiver, args) {
      const request = Reflect.apply(target, receiver, args);
      const path = localPath(args[0]);
      if (media.test(path)) {
        activeMedia++;
        const done = () => { activeMedia--; };
        request.then(done, done);
      } else if (activeMedia && feeds.size && settings.test(path)) {
        // Leave fast saves alone. Release a single socket only if the
        // original request is still waiting. Never retry a mutation here.
        const timer = browser.setTimeout(() => {
          if (activeMedia) for (const feed of feeds) {
            if (feed.readyState === Source.OPEN) {
              feed.yieldConnection();
              break;
            }
          }
        }, 250);
        const done = () => browser.clearTimeout(timer);
        request.then(done, done);
      }
      return request;
    }
  });
}
