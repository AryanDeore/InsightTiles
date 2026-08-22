import { buildPdfDeepLink } from "@/lib/pdfDeepLink";

export function exampleMedpacDeepLink(): string {
  return buildPdfDeepLink({
    documentId: "medpac-july-2026",
    phrase: "In recent years rebates grew particularly rapidly for",
  });
}
