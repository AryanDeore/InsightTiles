import { Claim } from "@/types/card";
import {
  buildPdfDeepLinkFromSourceUrl,
  extractPdfPageFromLocator,
} from "@/lib/pdfDeepLink";

const TEXT_FRAGMENT_WORDS = 8;
const RANGE_START_WORDS = 13;
const RANGE_END_WORDS = 6;

function collapseWhitespace(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

function stripOuterQuotes(text: string): string {
  return text.replace(/^["'“”‘’]+|["'“”‘’]+$/g, "");
}

function cleanClaimText(text: string): string {
  const cleaned = collapseWhitespace(stripOuterQuotes(text));
  return cleaned.replace(/[\u0000-\u001F]+/g, "").trim();
}

function wordsFrom(text: string): string[] {
  return text
    .split(" ")
    .map((word) => word.replace(/^[^\w$%]+|[^\w$%]+$/g, ""))
    .filter(Boolean);
}

function isPdfUrl(url: string): boolean {
  try {
    const parsed = new URL(url);
    return parsed.pathname.toLowerCase().endsWith(".pdf");
  } catch {
    return url.toLowerCase().split(/[?#]/)[0].endsWith(".pdf");
  }
}

function extractPageNumber(locator?: string | null): string | null {
  if (!locator) return null;

  const match = locator.match(/(?:page|p\.?)[\s:]*([0-9]{1,4})/i);
  return match?.[1] ?? null;
}

function buildPdfSearchQuery(text: string): string {
  const cleaned = cleanClaimText(text);
  const tokens = cleaned.split(" ").filter(Boolean);
  const phrase = tokens.slice(0, 10).join(" ").trim();
  return phrase.replace(/[.!?]+$/g, "");
}

function phraseFromTokens(tokens: string[], words: number): string {
  if (tokens.length === 0) return "";
  return tokens.slice(0, Math.min(words, tokens.length)).join(" ").trim();
}

function lastPhraseFromTokens(tokens: string[], words: number): string {
  if (tokens.length === 0) return "";
  return tokens.slice(Math.max(0, tokens.length - words)).join(" ").trim();
}

function stripTrailingSentencePunctuation(text: string): string {
  return text.trim().replace(/[.!?]+$/g, "");
}

function splitSentences(text: string): string[] {
  return text
    .split(/(?<=[.!?])\s+/)
    .map((part) => part.trim())
    .filter(Boolean);
}

function buildPrefixDirective(text: string): string | null {
  const cleaned = cleanClaimText(text);
  if (!cleaned) return null;

  const tokens = cleaned.split(" ").filter(Boolean);
  if (tokens.length >= 3) {
    const phrase = phraseFromTokens(tokens, TEXT_FRAGMENT_WORDS);
    if (phrase) {
      return encodeURIComponent(stripTrailingSentencePunctuation(phrase));
    }
  }

  return encodeURIComponent(cleaned);
}

function buildRangeDirective(text: string): string | null {
  const cleaned = cleanClaimText(text);
  if (!cleaned) return null;

  const sentences = splitSentences(cleaned);
  const startTokens = (sentences[0] || cleaned).split(" ").filter(Boolean);
  const start = stripTrailingSentencePunctuation(
    phraseFromTokens(startTokens, RANGE_START_WORDS)
  );

  if (!start) return null;

  if (sentences.length < 2) {
    return encodeURIComponent(start);
  }

  const endTokens = sentences[sentences.length - 1].split(" ").filter(Boolean);
  const end = stripTrailingSentencePunctuation(
    lastPhraseFromTokens(endTokens, RANGE_END_WORDS)
  );

  if (!end || end === start) {
    return encodeURIComponent(start);
  }

  return `${encodeURIComponent(start)},${encodeURIComponent(end)}`;
}

function getCitationText(claim: Pick<Claim, "citation_text" | "text">): string | null {
  const citation = claim.citation_text ? cleanClaimText(claim.citation_text) : "";
  if (citation.length >= 20) {
    return citation;
  }
  return null;
}

function isAbsoluteHttpUrl(url: string): boolean {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function buildPrimarySourceUrl(
  claim: Pick<Claim, "citation_text" | "source_url" | "source_locator" | "text">
): string | null {
  if (!claim.source_url) return null;
  if (!isAbsoluteHttpUrl(claim.source_url)) return null;

  const sourceUrl = claim.source_url;
  const baseUrl = sourceUrl.split("#")[0];
  const existingHash = sourceUrl.includes("#") ? sourceUrl.split("#")[1] : "";

  const citationText = getCitationText(claim);
  const fallbackText = cleanClaimText(claim.text);

  if (isPdfUrl(sourceUrl)) {
    const pdfSearchPhrase =
      buildPdfSearchQuery(citationText || fallbackText) || citationText || fallbackText;

    const viewerUrl = buildPdfDeepLinkFromSourceUrl({
      sourceUrl,
      phrase: pdfSearchPhrase,
      page: extractPdfPageFromLocator(claim.source_locator),
    });
    if (viewerUrl) {
      return viewerUrl;
    }

    const page = extractPageNumber(claim.source_locator);
    const search = buildPdfSearchQuery(citationText || fallbackText);

    const parts: string[] = [];
    if (page) parts.push(`page=${encodeURIComponent(page)}`);
    if (search) parts.push(`search=${encodeURIComponent(search)}`);

    return parts.length > 0 ? `${baseUrl}#${parts.join("&")}` : baseUrl;
  }

  const textDirective = citationText
    ? buildRangeDirective(citationText)
    : buildPrefixDirective(fallbackText);
  if (!textDirective) {
    return sourceUrl;
  }

  const fragmentPrefix = existingHash ? `${existingHash}:~:text=` : ":~:text=";
  return `${baseUrl}#${fragmentPrefix}${textDirective}`;
}
