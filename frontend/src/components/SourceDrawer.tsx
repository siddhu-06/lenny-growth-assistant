import { ExternalLink, Quote, X } from 'lucide-react'
import type { Citation } from '../types'

interface Props {
  citation: Citation | null
  onClose: () => void
}
export function SourceDrawer({ citation, onClose }: Props) {
  if (!citation) return null
  return (
    <div className="drawer-backdrop" onMouseDown={onClose}>
      <aside className="source-drawer" onMouseDown={(event) => event.stopPropagation()} aria-label="Source details">
        <header>
          <div>
            <span className="source-id">{citation.id}</span>
            <p className="eyebrow">Transcript evidence</p>
          </div>
          <button className="icon-button" onClick={onClose} title="Close source details"><X size={18} /></button>
        </header>
        <div className="source-meta">
          <h2>{citation.title}</h2>
          <p>{citation.guest}{citation.publish_date ? ` · ${new Date(citation.publish_date).getFullYear()}` : ''}</p>
        </div>
        <blockquote><Quote size={19} />{citation.excerpt}</blockquote>
        {citation.url && (
          <a className="source-link" href={citation.url} target="_blank" rel="noreferrer">
            Open original episode <ExternalLink size={15} />
          </a>
        )}
        <p className="repository-path">{citation.repository_path} · chunk {citation.ordinal + 1}</p>
      </aside>
    </div>
  )
}
