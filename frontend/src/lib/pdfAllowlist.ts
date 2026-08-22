export interface PdfDocumentConfig {
  id: string;
  filename: string;
  upstreamUrl: string;
  /** Path to the pinned copy under Data/, relative to the repo root. This is
   * the exact file the evidence pipeline extracted claims and page numbers
   * from, so it's served instead of re-fetching upstreamUrl live: a live
   * fetch would (a) make every citation click depend on medpac.gov's
   * uptime/latency, and (b) risk mismatching claims/pages against the
   * source if MedPAC ever republishes the file.
   */
  localPath: string;
}

export const PDF_DOCUMENTS: Record<string, PdfDocumentConfig> = {
  "medpac-july-2026": {
    id: "medpac-july-2026",
    filename: "July2026_MedPAC_DataBook_SEC.pdf",
    upstreamUrl:
      "https://www.medpac.gov/wp-content/uploads/2026/07/July2026_MedPAC_DataBook_SEC.pdf",
    localPath: "Data/MedPAC_DataBook_SEC.pdf",
  },
};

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
