import { NextRequest } from "next/server";
import { getPdfDocumentById } from "@/lib/pdfAllowlist";

// The backend owns the pinned PDF file (Data/) and streams it with Range
// support; proxying here keeps the frontend image free of that ~15MB file
// and the repo-root path assumptions a standalone Next.js container can't
// satisfy (Railway builds the frontend from its own subtree, so it never
// has Data/ in its build context). Same env var the client bundle already
// uses to reach the backend (see lib/api.ts) — this route runs server-side,
// so it isn't restricted to NEXT_PUBLIC_-only variables, but reusing it
// avoids introducing a second backend-URL setting to keep in sync.
const BACKEND_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const rateWindowMs = 60_000;
const maxRequestsPerWindow = 60;
const inMemoryRateLimit = new Map<string, { count: number; windowStart: number }>();
let requestCounter = 0;

export const runtime = "nodejs";

function jsonError(status: number, message: string): Response {
  return new Response(JSON.stringify({ error: message }), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}

function getClientKey(req: NextRequest): string {
  const forwarded = req.headers.get("x-forwarded-for") || "";
  const first = forwarded.split(",")[0]?.trim();
  if (first) return first;
  return req.headers.get("x-real-ip") || "unknown";
}

function isRateLimited(clientKey: string): boolean {
  const now = Date.now();
  requestCounter += 1;

  if (requestCounter % 500 === 0) {
    for (const [key, value] of inMemoryRateLimit.entries()) {
      if (now - value.windowStart > rateWindowMs * 2) {
        inMemoryRateLimit.delete(key);
      }
    }
  }

  const current = inMemoryRateLimit.get(clientKey);

  if (!current || now - current.windowStart > rateWindowMs) {
    inMemoryRateLimit.set(clientKey, { count: 1, windowStart: now });
    return false;
  }

  current.count += 1;
  if (current.count > maxRequestsPerWindow) {
    return true;
  }

  return false;
}

function copyHeaderIfPresent(
  src: Headers,
  dest: Headers,
  srcName: string,
  destName?: string
): void {
  const value = src.get(srcName);
  if (value) {
    dest.set(destName || srcName, value);
  }
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ documentId: string }> }
): Promise<Response> {
  const { documentId } = await context.params;

  const clientKey = getClientKey(request);
  if (isRateLimited(clientKey)) {
    return jsonError(429, "Rate limit exceeded. Please retry shortly.");
  }

  const doc = getPdfDocumentById(documentId);
  if (!doc) {
    return jsonError(404, "Unknown document ID.");
  }

  const rangeHeader = request.headers.get("range");
  const upstreamHeaders = new Headers();
  if (rangeHeader) {
    upstreamHeaders.set("Range", rangeHeader);
  }

  let upstreamResponse: Response;
  try {
    upstreamResponse = await fetch(`${BACKEND_URL}/api/pdfs/${documentId}`, {
      headers: upstreamHeaders,
      cache: "no-store",
    });
  } catch {
    return jsonError(502, "Failed to reach the backend PDF service.");
  }

  if (!upstreamResponse.ok && upstreamResponse.status !== 206) {
    if (upstreamResponse.status === 404) {
      return jsonError(404, "PDF is unavailable.");
    }
    return jsonError(502, `Backend PDF service returned ${upstreamResponse.status}.`);
  }

  const responseHeaders = new Headers();
  responseHeaders.set("Content-Type", "application/pdf");
  copyHeaderIfPresent(upstreamResponse.headers, responseHeaders, "content-disposition", "Content-Disposition");
  copyHeaderIfPresent(upstreamResponse.headers, responseHeaders, "cache-control", "Cache-Control");
  copyHeaderIfPresent(upstreamResponse.headers, responseHeaders, "accept-ranges", "Accept-Ranges");
  copyHeaderIfPresent(upstreamResponse.headers, responseHeaders, "content-length", "Content-Length");
  copyHeaderIfPresent(upstreamResponse.headers, responseHeaders, "content-range", "Content-Range");
  responseHeaders.set("X-Content-Type-Options", "nosniff");

  return new Response(upstreamResponse.body, {
    status: upstreamResponse.status,
    headers: responseHeaders,
  });
}
