import { resolvePdfDocumentIdFromSourceUrl } from "@/lib/pdfAllowlist";

interface BuildPdfDeepLinkInput {
  documentId: string;
  phrase: string;
  page?: number | null;
}

function sanitizePage(page?: number | null): number | null {
  if (!page) return null;
  if (!Number.isInteger(page) || page < 1) return null;
  return page;
}

export function buildPdfDeepLink({
  documentId,
  phrase,
  page,
}: BuildPdfDeepLinkInput): string {
  const file = encodeURIComponent(`/api/pdfs/${documentId}`);
  const hash = new URLSearchParams();

  const safePage = sanitizePage(page);
  if (safePage) {
    hash.set("page", String(safePage));
  }
  hash.set("search", phrase);

  return `/pdfjs/web/viewer.html?file=${file}#${hash.toString()}`;
}

export function extractPdfPageFromLocator(locator?: string | null): number | null {
  if (!locator) return null;
  const match = locator.match(/(?:page|p\\.?)[\\s:]*([0-9]{1,4})/i);
  if (!match) return null;

  const value = Number(match[1]);
  if (!Number.isInteger(value) || value < 1) return null;
  return value;
}

export function buildPdfDeepLinkFromSourceUrl(input: {
  sourceUrl?: string | null;
  phrase: string;
  page?: number | null;
}): string | null {
  const documentId = resolvePdfDocumentIdFromSourceUrl(input.sourceUrl);
  if (!documentId) return null;

  return buildPdfDeepLink({
    documentId,
    phrase: input.phrase,
    page: input.page,
  });
}

export function buildMedpacExampleDeepLink(): string {
  return buildPdfDeepLink({
    documentId: "medpac-july-2026",
    phrase: "In recent years rebates grew particularly rapidly for",
  });
}
