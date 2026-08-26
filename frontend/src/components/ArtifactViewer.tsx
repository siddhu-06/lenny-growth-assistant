import { useMemo, useState } from 'react'
import { Check, Code2, Copy, Download, Eye, FileText } from 'lucide-react'
import type { Artifact } from '../types'
import { artifactDocument } from '../security'

interface Props {
  artifact: Artifact | null
}
export function ArtifactViewer({ artifact }: Props) {
  const [view, setView] = useState<'preview' | 'source'>('preview')
  const [copied, setCopied] = useState(false)
  const srcDoc = useMemo(
    () => (artifact ? artifactDocument(artifact.content, artifact.kind) : ''),
    [artifact],
  )

  async function copyArtifact() {
    if (!artifact) return
    await navigator.clipboard.writeText(artifact.content)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1500)
  }

  function downloadArtifact() {
    if (!artifact) return
    const extension = artifact.kind === 'html' ? 'html' : 'md'
    const blob = new Blob([artifact.content], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${artifact.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}.${extension}`
    link.click()
    URL.revokeObjectURL(url)
  }

  if (!artifact) {
    return (
      <section className="artifact-panel artifact-empty" aria-label="Artifact viewer">
        <div className="artifact-empty-mark"><FileText size={25} /></div>
        <p className="eyebrow">Artifact workspace</p>
        <h2>Your working document will open here.</h2>
        <p>Ask for a brief, an HTML page, or a Ship 30 essay to turn the conversation into something reusable.</p>
      </section>
    )
  }

  return (
    <section className="artifact-panel" aria-label="Artifact viewer">
      <header className="artifact-header">
        <div className="artifact-heading">
          <span className="artifact-kind">{artifact.kind}</span>
          <h2>{artifact.title}</h2>
        </div>
        <div className="artifact-tools">
          <div className="segmented" aria-label="Artifact view">
            <button className={view === 'preview' ? 'active' : ''} onClick={() => setView('preview')} title="Preview">
              <Eye size={16} /><span>Preview</span>
            </button>
            <button className={view === 'source' ? 'active' : ''} onClick={() => setView('source')} title="Source">
              <Code2 size={16} /><span>Source</span>
            </button>
          </div>
          <button className="icon-button" onClick={copyArtifact} title="Copy artifact">
            {copied ? <Check size={17} /> : <Copy size={17} />}
          </button>
          <button className="icon-button" onClick={downloadArtifact} title="Download artifact">
            <Download size={17} />
          </button>
        </div>
      </header>
      {view === 'preview' ? (
        <iframe
          className="artifact-frame"
          sandbox=""
          srcDoc={srcDoc}
          title={`Preview of ${artifact.title}`}
        />
      ) : (
        <pre className="artifact-source"><code>{artifact.content}</code></pre>
      )}
    </section>
  )
}
