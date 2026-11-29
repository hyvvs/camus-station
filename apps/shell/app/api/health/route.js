export const dynamic = 'force-dynamic';

export function GET() {
  return Response.json(
    {
      shell: 'ok',
      phase: 'local-navigation-foundation',
      integration: 'not-wired',
      sharedSignIn: false,
      prefixRoutingVerified: false,
      skillsHubWired: false,
    },
    { headers: { 'Cache-Control': 'no-store' } },
  );
}
