// Provider exceptions can contain request headers, response bodies and user
// input. Keep the native timestamp, severity and operation, plus safe fields.
const providerTags = new Set([
  'TTS API', 'TTS', 'TTSProviders', 'NarrationTTS', 'Transcription', 'QwenVoiceClone',
  'ImageGeneration API', 'VideoGeneration API', 'AgentGenerateImage', 'AgentGenerateVideo',
  'MediaOrchestrator', 'GenerationRunMedia', 'SearXNG', 'BaiduSearch', 'ClaudeSearch',
  'LLM', 'LLM Fallback', 'LLM Provider Fetch', 'AIProviders', 'ProxyFetch', 'ProbeModels',
  'Verify Model', 'Verify PDF Provider', 'VerifyImageProvider', 'VerifyVideoProvider',
]);

/** @param {string} tag @param {string} level @param {unknown[]} args */
export function diagnosticArgs(tag, level, args) {
  if (!providerTags.has(tag) || (level !== 'warn' && level !== 'error')) return args;
  const summary = level === 'error' ? 'Provider request failed' : 'Provider warning';
  for (const arg of args) {
    if (!arg || typeof arg !== 'object') continue;
    const status = 'status' in arg ? arg.status : 'statusCode' in arg ? arg.statusCode : undefined;
    if (typeof status === 'number' && Number.isInteger(status) && status >= 400 && status <= 599)
      return [summary + ' (HTTP ' + status + ')'];
    if (arg instanceof Error && (arg.name === 'AbortError' || arg.name === 'TimeoutError'))
      return [summary + (arg.name === 'AbortError' ? ' (cancelled)' : ' (timeout)')];
  }
  return [summary];
}
