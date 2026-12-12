// Only the continuous host aliases native imports to this adapter. Standalone
// builds retain the original module. Its storage, grants and navigator stay native.
import {scopedUrl as nativeScopedUrl} from '@native-tutor-workspace-scope';
import {tutorTransportUrl} from './tutor-transport.mjs';
export * from '@native-tutor-workspace-scope';
export function scopedUrl(path: string, workspaceId?: string): string {
  return tutorTransportUrl(nativeScopedUrl(path, workspaceId), typeof window === 'undefined' ? 'http://workspace.local' : window.location.origin);
}
