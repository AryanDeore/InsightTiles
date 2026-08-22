export interface PdfDocumentConfig {
  id: string;
  filename: string;
  upstreamUrl: string;
}

export const PDF_DOCUMENTS: Record<string, PdfDocumentConfig> = {
  "medpac-july-2026": {
    id: "medpac-july-2026",
    filename: "July2026_MedPAC_DataBook_SEC.pdf",
    upstreamUrl:
      "https://www.medpac.gov/wp-content/uploads/2026/07/July2026_MedPAC_DataBook_SEC.pdf",
  },
};

export const ALLOWED_PDF_HOSTS = new Set(["www.medpac.gov"]);

export function getPdfDocumentById(documentId: string): PdfDocumentConfig | null {
  return PDF_DOCUMENTS[documentId] ?? null;
}

export function resolvePdfDocumentIdFromSourceUrl(
  sourceUrl?: string | null
): string | null {
  if (!sourceUrl) return null;

  const normalized = sourceUrl.split("#")[0].trim();
  for (const doc of Object.values(PDF_DOCUMENTS)) {
    if (normalized === doc.upstreamUrl) {
      return doc.id;
    }
  }

  return null;
}
