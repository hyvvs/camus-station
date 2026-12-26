import {gatewayPost} from '../lib/gateway.mjs';

// Only structured teaching records are private here. Preserve normal lesson
// text (even when it discusses these names), binary assets and extension data.
// Copy changed branches only. The original scene is also used for citation checks.
const privateKeys = new Set([
  "learner_profile", "learnerProfile", "teaching_preferences", "teachingPreferences",
  "teaching_observations", "teachingObservations", "camus_teaching", "camusTeaching",
]);

function privateRecord(value) {
  return value && typeof value === "object" && (
    (Number.isInteger(value.accessRevision) && typeof value.enabled === "boolean" &&
      typeof value.paused === "boolean") ||
    (typeof value.window === "string" && value.available === true &&
      Number.isFinite(value.since) && Number.isFinite(value.now)) ||
    (typeof value.recommendations === "boolean" && Number.isInteger(value.reviewRevision)) ||
    (Number.isInteger(value.revision) && Object.hasOwn(value, "updated") &&
      ["general","subjects","assignments"].every(key=>value[key] && typeof value[key] === "object" &&
        !Array.isArray(value[key])))
  );
}

export function sharedLesson(value) {
  if (!value || typeof value !== "object") return value;
  if (privateRecord(value)) return {};
  const array = Array.isArray(value);
  if (!array && Object.getPrototypeOf(value) !== Object.prototype && Object.getPrototypeOf(value) !== null)
    return value;
  let copy;
  for (const [key, child] of Object.entries(value)) {
    const omit = key === "learner_profile_prompt" || key === "learnerProfilePrompt" ||
      (privateKeys.has(key) && child && typeof child === "object") || privateRecord(child);
    const next = omit ? undefined : sharedLesson(child);
    if (!omit && next === child) continue;
    copy ??= array ? value.slice() : {...value};
    if (omit && !array) delete copy[key];
    else copy[key] = omit ? null : next;
  }
  return copy ?? value;
}

// Match study_citations.scene_stamp over the serialized native scene. Exclude
// order and timestamps, which change when the user simply reopens the lesson.
function canonical(value) {
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (!value || typeof value !== 'object') return JSON.stringify(value);
  return '{' + Object.keys(value).sort().map(key =>
    JSON.stringify(key) + ':' + canonical(value[key])).join(',') + '}';
}

async function descriptor(scene) {
  const values = [scene.id, scene.type, scene.content, scene.actions, scene.title];
  const bytes = new TextEncoder().encode(canonical(JSON.parse(JSON.stringify(values))));
  const sum = await crypto.subtle.digest('SHA-256', bytes);
  return {id: scene.id, stamp: Array.from(new Uint8Array(sum), b => b.toString(16).padStart(2,'0')).join('')};
}

export function isReading(scene) {
  const elements = scene.content?.canvas?.elements;
  return scene.type === 'slide' && Array.isArray(elements) && elements.some(element =>
    /^citation-[1-5]$/.test(element.id) &&
    elements.some(other => other.id === element.id.replace('citation-', 'passage-')));
}

export async function nativeEvidence(stage, scenes, toast, post = gatewayPost) {
  const result = new Map();
  const reading = scenes.filter(isReading);
  if (!reading.length) return result;
  try {
    if (!stage || reading.length > 5 || new Set(scenes.map(s => s.id)).size !== scenes.length)
      throw Error('Ambiguous scene selection');
    const chosen = await Promise.all(reading.map(descriptor));
    const {sources} = await post('/study-context/materials/citation/bundle',
      {stage, scenes: chosen}, false, AbortSignal.timeout(20000));
    const current = await Promise.all(reading.map(descriptor));
    for (const row of sources) {
      const match = item => item.id === row.id && item.stamp === row.stamp;
      if (!chosen.some(match) || !current.some(match) ||
          !/^[a-f0-9]{24}$/.test(row.reference) || !/^[a-f0-9]{64}$/.test(row.edition) ||
          ![row.unit, row.character].every(n => Number.isSafeInteger(n) && n > 0) ||
          typeof row.excerpt !== 'string') continue;
      // Only fixed cue labels and verified times can enter script, note or HTML output.
      const timing = typeof row.timing === 'string' && row.timing.length <= 90 &&
        /^(Transcribed audio|Captions|Subtitles|Chapter marker \(no speech\)|Media segment) · (No timestamp|\d{1,6}:[0-5]\d:[0-5]\d(?:\.\d{1,6})?(?: to \d{1,6}:[0-5]\d:[0-5]\d(?:\.\d{1,6})?)?)$/.test(row.timing)
        ? ' · ' + row.timing : '';
      const locator = 'Camus ref ' + row.reference + ' · Unit ' + row.unit +
        ' · Character ' + row.character + (row.ocr ? ' · OCR' : '') + timing + ' · Edition ' + row.edition;
      result.set(row.id, {locator, reference: row.reference, timing, excerpt: row.excerpt});
    }
  } catch {
    // An offline classroom or an unavailable original must not block native downloads.
    result.clear();
  }
  if (result.size !== reading.length)
    toast.warning('Some sources could not be verified. Their references were omitted.');
  return result;
}

// Native Markdown joins single newlines, so encode punctuation in the added
// plain-text quotation instead of allowing an excerpt to create links or HTML.
function quotation(text, format) {
  if (format !== 'md') return text;
  return text.replace(/[!-/:-@[-\x60{-~]/g, c => '&#' + c.charCodeAt(0) + ';');
}

export function citedScripts(scenes, scripts, evidence, format, fallback) {
  if (!evidence.size) return scripts;
  const byId = new Map(scripts.map(item => [item.sceneId, item]));
  const output = [];
  for (const scene of scenes) {
    const script = byId.get(scene.id);
    const source = evidence.get(scene.id);
    if (!source) {
      if (script) output.push(script);
      continue;
    }
    const text = script?.text || quotation(source.excerpt, format);
    output.push({sceneId: scene.id, sceneTitle: scene.title || fallback(scene.order),
      sceneOrder: scene.order, text: text + '\n\n' + source.locator});
  }
  return output;
}

// Put the code inside the existing source footer of the offline copy.
// Keep the original stage, manifest format, player and media unchanged.
export function offlineScenes(scenes, evidence) {
  if (!evidence.size) return scenes;
  return scenes.map(scene => {
    const source = evidence.get(scene.id);
    if (!source) return scene;
    const {content} = scene;
    const elements = content.canvas.elements.map(element => {
      if (!/^citation-[1-5]$/.test(element.id) || element.type !== 'text') return element;
      const code = '<p><span style="font-size:' + (source.timing ? 14 : 16) + 'px">Camus ref ' +
        source.reference + (source.timing || '') + '</span></p>';
      return {...element, content:element.content + code, height:Math.max(element.height,55)};
    });
    return {...scene, content:{...content,canvas:{...content.canvas,elements}}};
  });
}

export function archiveReferences(scenes, evidence) {
  return scenes.flatMap(({id}, i) => evidence.has(id)
    ? ['Scene ' + (i + 1) + ' · ' + evidence.get(id).locator] : []).join('\n\n');
}
