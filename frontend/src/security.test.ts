import { describe, expect, it } from 'vitest'
import { artifactDocument, renderMarkdown, sanitizeMarkup } from './security'

describe('artifact security', () => {
  it('removes executable and navigation-capable markup', () => {
    const result = sanitizeMarkup('<h1 onclick="alert(1)">Hi</h1><script>alert(1)</script><form action="https://bad.example"><button>Go</button></form>')
    expect(result).toContain('<h1>Hi</h1>')
    expect(result).not.toContain('onclick')
    expect(result).not.toContain('<script')
    expect(result).not.toContain('<form')
  })

  it('turns source ids into safe citation controls', () => {
    const result = renderMarkdown('Evidence [S2].', true)
    expect(result).toContain('data-citation="S2"')
    expect(result).toContain('citation-ref')
  })

  it('adds a restrictive CSP to artifact documents', () => {
    const result = artifactDocument('# Brief', 'markdown')
    expect(result).toContain("default-src 'none'")
    expect(result).toContain('<h1>Brief</h1>')
  })
})
