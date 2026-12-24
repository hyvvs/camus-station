# 0094 · Source selection and offline skill installation

24 December 2026 · Private candidate · Work 4 · S5-01 and partial S5-02. Extends [Skills discovery](0082-channel-identity-and-skill-discovery.md), [collection recovery](0092-resuming-skill-collections.md) and [portable skills](0093-portable-skill-recovery.md).

## An explicit search in the existing install panel

Keep GitHub as the default. Opening Skills, typing and switching sources send no search. Choose skills.sh or Both to include the catalog. Only a submitted, validated query is used. GitHub keeps its public agent-skill topic filter and blank browsing. Catalog searches need at least two characters. No automatic query expansion, credentials, proxy inheritance, stored search history or background retries.

Use the [public search route used by the skills CLI](https://github.com/vercel-labs/skills/blob/main/src/sources/search.ts) with a 12-result limit. It is separate from the [versioned API](https://skills.sh/docs/api) that documents Vercel authentication. No CLI installation or code reuse, OIDC token, account, model request, skill execution, skill network grant or telemetry. The public route can change. If a directory times out, returns a redirect or exceeds the size limit, retain results from the other selected directory. Keep both local files and direct links available. Do not retry against an unselected source.

## Identity before installation

Group results by the normalized GitHub owner and repository. Keep different publishers and distinct skills in a single repository individually selectable. Collapse repeated identical targets. Withhold conflicting numeric identities within a GitHub result set, including any associated catalog suggestions. Treat every directory entry as untrusted. Reconstruct only allowed skill links from valid identifiers and ignore arbitrary install URLs. A catalog hint does not prove a publisher, license, compatibility or trust.

Only opening a result requests a GitHub preview. Where available, carry the directory's numeric repository and publisher identity to both the repository and individual skill choices. A catalog-only choice establishes the actual public repository identity at preview. Recheck the commit and the repository around the archive read and keep the requested skill filter. Reuse the existing package review, consent, staging, rollback and disabled installation flows. Existing grants and saved work stay with the original installation.

## Local access

Bound search and remote preview concurrency separately from local import and export. Abort a pending search when its inputs change or a local review starts. Ignore late responses. Canceling a remote preview stops waiting in the browser. The service may finish its bounded read, but cannot apply a package on its own. Local archives and folders still need a running local Camus gateway, readable files and the usual review. Offline here means no public internet connection is needed. There is no new cache of downloaded third-party packages.

No changes to persistent formats, dependencies, the two engine trees or release approvals. External publisher transfers, live package installation and acceptance on physical machines remain separate.
