// Private Classroom build only. A transaction-scoped host hook must first
// redeem the one-use capability with the gateway. No client-supplied run input.
import type { NextRequest } from 'next/server';
import { withRequestOwner } from '@/lib/server/identity/with-owner';
import { getGenerationRunHooks } from '@/lib/server/generation-run-hooks/registry';
import { startGenerationRun } from '@/lib/server/generation/run/start';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

function ready() {
  return Reflect.get(globalThis, Symbol.for('camus.source.worker')) === true &&
    getGenerationRunHooks().name === 'camus-source-course';
}

export async function GET(req: NextRequest) {
  return withRequestOwner(req, async () => ready() ?
    Response.json({sourceCourse:1}) : new Response(null,{status:503}));
}

export async function POST(req: NextRequest) {
  return withRequestOwner(req, async principal => {
    if (!ready() || !/^[a-f0-9]{64}$/.test(req.headers.get('x-camus-course') || ''))
      return new Response(null,{status:409});
    try {
      const row = await startGenerationRun(principal.ownerId, {
        requirement:'Camus passage study',materialIds:[],interactive:false,taskEngine:false,
        agents:{mode:'auto'},outlineReview:'auto',
      }, {principal,request:req,origin:'generation-runs'});
      return Response.json({id:row.id},{status:202});
    } catch { return new Response(null,{status:409}); }
  });
}
