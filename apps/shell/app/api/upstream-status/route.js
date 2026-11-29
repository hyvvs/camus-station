import { readConfig } from '../../../lib/config.mjs';
import { readUpstreamStatus } from '../../../lib/health.mjs';

export const dynamic = 'force-dynamic';

export async function GET() {
  return Response.json(
    await readUpstreamStatus(readConfig()),
    { headers: { 'Cache-Control': 'no-store' } },
  );
}
