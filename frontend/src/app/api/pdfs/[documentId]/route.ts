import { NextRequest } from "next/server";
import { createReadStream, statSync } from "node:fs";
import path from "node:path";
import { Readable } from "node:stream";
import { getPdfDocumentById } from "@/lib/pdfAllowlist";

// process.cwd() is the Next.js project root (frontend/) under `next dev`
// and `next start`; the repo root, where Data/ lives, is one level up.
const REPO_ROOT = path.join(process.cwd(), "..");
const CACHE_CONTROL = "public, max-age=86400, immutable";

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

/** Parses a single-range `Range: bytes=start-end` header (the only form
 * pdf.js's range-transport sends). Returns null for anything else, callers
 * treat that as "serve the full file". */
function parseRange(
  rangeHeader: string | null,
  size: number
): { start: number; end: number } | null {
  if (!rangeHeader) return null;
  const match = /^bytes=(\d*)-(\d*)$/.exec(rangeHeader.trim());
  if (!match) return null;

  const [, startStr, endStr] = match;
  if (!startStr && !endStr) return null;

  let start: number;
  let end: number;
  if (!startStr) {
    // Suffix range: last N bytes.
    const suffixLength = Number(endStr);
    start = Math.max(0, size - suffixLength);
    end = size - 1;
  } else {
    start = Number(startStr);
    end = endStr ? Number(endStr) : size - 1;
  }

  if (!Number.isFinite(start) || !Number.isFinite(end) || start > end || start < 0 || end >= size) {
    return null;
  }
  return { start, end };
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

  const filePath = path.join(REPO_ROOT, doc.localPath);

  let stat;
  try {
    stat = statSync(filePath);
  } catch {
    return jsonError(404, "PDF is not available locally.");
  }

  const size = stat.size;
  const rangeHeader = request.headers.get("range");
  const range = parseRange(rangeHeader, size);

  if (rangeHeader && !range) {
    return new Response(null, {
      status: 416,
      headers: { "Content-Range": `bytes */${size}` },
    });
  }

  const responseHeaders = new Headers();
  responseHeaders.set("Content-Type", "application/pdf");
  responseHeaders.set("Content-Disposition", `inline; filename="${doc.filename}"`);
  responseHeaders.set("Cache-Control", CACHE_CONTROL);
  responseHeaders.set("Accept-Ranges", "bytes");
  responseHeaders.set("X-Content-Type-Options", "nosniff");
  responseHeaders.set("Last-Modified", stat.mtime.toUTCString());
  responseHeaders.set("ETag", `"${doc.id}-${size}-${stat.mtimeMs}"`);

  if (range) {
    const { start, end } = range;
    responseHeaders.set("Content-Range", `bytes ${start}-${end}/${size}`);
    responseHeaders.set("Content-Length", String(end - start + 1));
    const stream = createReadStream(filePath, { start, end });
    return new Response(Readable.toWeb(stream) as ReadableStream, {
      status: 206,
      headers: responseHeaders,
    });
  }

  responseHeaders.set("Content-Length", String(size));
  const stream = createReadStream(filePath);
  return new Response(Readable.toWeb(stream) as ReadableStream, {
    status: 200,
    headers: responseHeaders,
  });
}
