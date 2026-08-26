import DOMPurify from 'dompurify'
import { marked } from 'marked'

const forbiddenTags = ['script', 'form', 'iframe', 'object', 'embed', 'base', 'meta', 'link']

export function sanitizeMarkup(markup: string): string {
  return DOMPurify.sanitize(markup, {
    FORBID_TAGS: forbiddenTags,
    FORBID_ATTR: ['srcset', 'formaction', 'target'],
    ALLOW_DATA_ATTR: true,
  })
}
export function renderMarkdown(markdown: string, citations = false): string {
  const html = marked.parse(markdown, { async: false }) as string
  const withCitations = citations
    ? html.replace(/\[(S\d+)\]/g, '<button class="citation-ref" data-citation="$1">[$1]</button>')
    : html
  return sanitizeMarkup(withCitations)
}

export function artifactDocument(content: string, kind: 'markdown' | 'html'): string {
  const body = kind === 'markdown' ? renderMarkdown(content) : sanitizeMarkup(content)
  return `<!doctype html>
<html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:;">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { color-scheme: light; font-family: Inter, ui-sans-serif, system-ui, sans-serif; color: #20211f; background: #fff; }
  body { max-width: 760px; margin: 0 auto; padding: 48px 44px 80px; line-height: 1.68; }
  h1 { font-family: Georgia, serif; font-size: 36px; line-height: 1.13; margin: 0 0 24px; letter-spacing: 0; }
  h2 { font-size: 21px; line-height: 1.3; margin: 36px 0 12px; letter-spacing: 0; }
  h3 { font-size: 16px; margin: 26px 0 8px; letter-spacing: 0; }
  p, li { font-size: 16px; }
  blockquote { border-left: 3px solid #d94b3d; margin-left: 0; padding-left: 18px; color: #555854; }
  code { background: #f1f2ef; padding: 2px 5px; border-radius: 3px; }
  pre { overflow: auto; background: #171916; color: #f7f7f5; padding: 18px; border-radius: 6px; }
  a { color: #1d63a9; }
  table { width: 100%; border-collapse: collapse; }
  th, td { border-bottom: 1px solid #dfe1dc; padding: 10px; text-align: left; }
  img { max-width: 100%; }
  @media (max-width: 600px) { body { padding: 28px 22px 56px; } h1 { font-size: 29px; } }
</style></head><body>${body}</body></html>`
}
