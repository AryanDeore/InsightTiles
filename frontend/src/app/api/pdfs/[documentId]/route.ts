import { NextRequest } from "next/server";
import {
  ALLOWED_PDF_HOSTS,
  getPdfDocumentById,
} from "@/lib/pdfAllowlist";

const FETCH_TIMEOUT_MS = 15_000;
const MAX_CONTENT_LENGTH_BYTES = 40 * 1024 * 1024;
const CACHE_CONTROL = "public, max-age=86400, s-maxage=604800, stale-while-revalidate=86400";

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

  let upstream: URL;
  try {
    upstream = new URL(doc.upstreamUrl);
  } catch {
    return jsonError(500, "Configured upstream URL is invalid.");
  }

  if (upstream.protocol !== "https:" || !ALLOWED_PDF_HOSTS.has(upstream.hostname)) {
    return jsonError(500, "Configured upstream URL is not allowlisted.");
  }

  const rangeHeader = request.headers.get("range");

  const upstreamHeaders = new Headers();
  if (rangeHeader) {
    upstreamHeaders.set("Range", rangeHeader);
  }
  upstreamHeaders.set("Accept", "application/pdf");

  const abort = new AbortController();
  const timeout = setTimeout(() => abort.abort(), FETCH_TIMEOUT_MS);

  let upstreamResponse: Response;
  try {
    upstreamResponse = await fetch(upstream.toString(), {
      method: "GET",
      headers: upstreamHeaders,
      redirect: "error",
      signal: abort.signal,
      cache: "no-store",
    });
  } catch (error) {
    clearTimeout(timeout);
    if (error instanceof Error && error.name === "AbortError") {
      return jsonError(504, "Upstream PDF request timed out.");
    }
    return jsonError(502, "Failed to fetch upstream PDF.");
  }
  clearTimeout(timeout);

  if (!upstreamResponse.ok && upstreamResponse.status !== 206) {
    if (upstreamResponse.status === 403 || upstreamResponse.status === 404) {
      return jsonError(upstreamResponse.status, "PDF is unavailable upstream.");
    }
    return jsonError(502, `Upstream returned ${upstreamResponse.status}.`);
  }

  const contentType = upstreamResponse.headers.get("content-type") || "";
  if (!contentType.toLowerCase().includes("application/pdf")) {
    return jsonError(502, "Upstream response is not a PDF.");
  }

  const contentLengthRaw = upstreamResponse.headers.get("content-length");
  if (contentLengthRaw) {
    const length = Number(contentLengthRaw);
    if (Number.isFinite(length) && length > MAX_CONTENT_LENGTH_BYTES) {
      return jsonError(413, "PDF exceeds configured size limit.");
    }
  }

  const contentRangeRaw = upstreamResponse.headers.get("content-range");
  if (contentRangeRaw) {
    const match = contentRangeRaw.match(/\/(\d+)$/);
    if (match) {
      const totalLength = Number(match[1]);
      if (Number.isFinite(totalLength) && totalLength > MAX_CONTENT_LENGTH_BYTES) {
        return jsonError(413, "PDF exceeds configured size limit.");
      }
    }
  }

  const responseHeaders = new Headers();
  responseHeaders.set("Content-Type", "application/pdf");
  responseHeaders.set("Content-Disposition", `inline; filename="${doc.filename}"`);
  responseHeaders.set("Cache-Control", CACHE_CONTROL);
  responseHeaders.set("Accept-Ranges", "bytes");
  responseHeaders.set("X-Content-Type-Options", "nosniff");

  copyHeaderIfPresent(upstreamResponse.headers, responseHeaders, "content-length", "Content-Length");
  copyHeaderIfPresent(upstreamResponse.headers, responseHeaders, "content-range", "Content-Range");
  copyHeaderIfPresent(upstreamResponse.headers, responseHeaders, "etag", "ETag");
  copyHeaderIfPresent(upstreamResponse.headers, responseHeaders, "last-modified", "Last-Modified");

  return new Response(upstreamResponse.body, {
    status: upstreamResponse.status,
    headers: responseHeaders,
  });
}
