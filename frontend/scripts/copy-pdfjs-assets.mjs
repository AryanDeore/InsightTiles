import { cpSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = resolve(__dirname, "..");

const copies = [
  {
    from: resolve(root, "node_modules/pdfjs-dist/build"),
    to: resolve(root, "public/pdfjs/build"),
  },
  {
    from: resolve(root, "node_modules/pdfjs-dist/web/pdf_viewer.mjs"),
    to: resolve(root, "public/pdfjs/web/pdf_viewer.mjs"),
  },
  {
    from: resolve(root, "node_modules/pdfjs-dist/web/pdf_viewer.css"),
    to: resolve(root, "public/pdfjs/web/pdf_viewer.css"),
  },
  {
    from: resolve(root, "node_modules/pdfjs-dist/web/images"),
    to: resolve(root, "public/pdfjs/web/images"),
  },
  {
    from: resolve(root, "node_modules/pdfjs-dist/cmaps"),
    to: resolve(root, "public/pdfjs/cmaps"),
  },
  {
    from: resolve(root, "node_modules/pdfjs-dist/standard_fonts"),
    to: resolve(root, "public/pdfjs/standard_fonts"),
  },
];

for (const entry of copies) {
  mkdirSync(dirname(entry.to), { recursive: true });
  cpSync(entry.from, entry.to, { recursive: true, force: true });
  console.log(`copied ${entry.from} -> ${entry.to}`);
}
