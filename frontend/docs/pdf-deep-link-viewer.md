# PDF deep-link viewer

This implements a production-focused, same-origin PDF viewer flow for a fixed MedPAC document using self-hosted PDF.js.

## What is included

- Self-hosted PDF.js assets at `public/pdfjs/...`
- Custom viewer at `/pdfjs/web/viewer.html`
- Same-origin API endpoint:
  - `GET /api/pdfs/:documentId`
- Strict allowlist mapping:
  - `medpac-july-2026` -> `https://www.medpac.gov/wp-content/uploads/2026/07/July2026_MedPAC_DataBook_SEC.pdf`
- Deep link builder utilities and examples

## File structure

- `src/app/api/pdfs/[documentId]/route.ts`
  - backend endpoint, allowlist, timeout, size checks, streaming, headers
- `src/lib/pdfAllowlist.ts`
  - document ID allowlist + upstream host allowlist
- `src/lib/pdfDeepLink.ts`
  - deep link generation/parsing helpers
- `src/lib/pdfDeepLink.example.ts`
  - requested example generator
- `public/pdfjs/web/viewer.html`
  - custom PDF.js viewer entrypoint
- `scripts/copy-pdfjs-assets.mjs`
  - syncs `pdfjs-dist` assets into `public/pdfjs`

## Setup commands

```bash
npm install
npm run pdfjs:sync
npm run dev
```

The `postinstall` script also runs `pdfjs:sync` automatically.

## Endpoint behavior

`GET /api/pdfs/medpac-july-2026`

Security and behavior details:

- Rejects unknown `documentId` with `404`
- Uses static mapping only; never accepts arbitrary upstream URL input
- Allows only HTTPS + allowlisted host (`www.medpac.gov`)
- Uses request timeout (`15s`)
- Uses response size limits (`40MB`, checks `content-length` and `content-range` total)
- Blocks redirects to avoid redirect chains to untrusted hosts (`redirect: "error"`)
- Forwards only `Range` header from caller
- Does not forward caller-controlled auth/cookie headers
- Returns:
  - `Content-Type: application/pdf`
  - `Content-Disposition: inline; filename="..."`
  - `Cache-Control: public, max-age=86400, s-maxage=604800, stale-while-revalidate=86400`
  - `Accept-Ranges: bytes`
- Copies optional upstream headers when present:
  - `Content-Length`, `Content-Range`, `ETag`, `Last-Modified`
- Includes simple in-memory rate limiting (`60 req/min/client-ip`)

## PDF.js route and deep-link format

Viewer route:

- `/pdfjs/web/viewer.html`

Deep-link format:

- `/pdfjs/web/viewer.html?file=%2Fapi%2Fpdfs%2Fmedpac-july-2026#search=<URL-ENCODED-PHRASE>`
- Optional page:
  - `/pdfjs/web/viewer.html?file=%2Fapi%2Fpdfs%2Fmedpac-july-2026#page=<1-BASED-PAGE>&search=<URL-ENCODED-PHRASE>`

Encoding notes:

- `file` is encoded once with `encodeURIComponent`
- `search` and `page` are encoded via `URLSearchParams`
- no double encoding

## Viewer auto-search behavior

The custom viewer:

- reads `search` and optional `page` from `location.hash` using `URLSearchParams`
- sets page if provided
- dispatches a PDF.js find event:

```js
{
  source: window,
  type: "",
  query: decodedSearch,
  phraseSearch: true,
  highlightAll: true,
  findPrevious: false,
}
```

- auto-navigates to first match via `PDFFindController` + `PDFLinkService`
- shows explicit "No matches found" status
- surfaces load/render/search errors in status UI

## Example generator function

```ts
import { buildPdfDeepLink } from "@/lib/pdfDeepLink";

const url = buildPdfDeepLink({
  documentId: "medpac-july-2026",
  phrase: "In recent years rebates grew particularly rapidly for",
});
```

Or use:

```ts
import { exampleMedpacDeepLink } from "@/lib/pdfDeepLink.example";
```

## Error handling coverage

Backend handles:

- unknown document id
- invalid mapping configuration
- upstream timeout
- upstream fetch failure
- upstream 403/404/5xx
- non-PDF upstream response
- oversized responses
- rate-limit exceed

Viewer handles:

- invalid `file` parameter
- PDF load failures
- unhandled rejections and runtime errors
- no-search-query state
- no-match state

## Test plan

1. **Happy path search**
   - Open generated MedPAC deep link.
   - Expect PDF rendered in app viewer.
   - Expect auto search without keyboard.
   - Expect first match selection and all highlights.

2. **Optional page + search**
   - Open deep link with `#page=24&search=...`.
   - Expect initial page set and search executed.

3. **No matches**
   - Use unique nonsense phrase.
   - Expect clear "No matches found" status.

4. **Invalid document id**
   - `GET /api/pdfs/unknown-id`
   - Expect `404` JSON error.

5. **Rate limit**
   - Burst >60 requests/minute from same client.
   - Expect `429`.

6. **Range request**
   - `curl -i -H 'Range: bytes=0-1023' http://localhost:3000/api/pdfs/medpac-july-2026`
   - Expect partial response behavior (if upstream supports) + range headers.

7. **Security checks**
   - Verify no route accepts arbitrary upstream URL.
   - Verify no caller headers (cookies/auth) are forwarded upstream.
   - Verify redirects are not followed.

8. **Build checks**
   - `npm run type-check`
   - `npm run build`

## Notes

- This is same-origin and avoids browser cross-origin limits for PDF search integration.
- For distributed deployments, move rate limiting to Redis or edge middleware.
- You can add stronger SSRF controls by resolving DNS and rejecting private CIDRs if needed.
