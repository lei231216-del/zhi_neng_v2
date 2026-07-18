import { FileText } from 'lucide-react'
import type { Citation } from '@/lib/types'

export function CitationList({ citations }: { citations: Citation[] }) {
  if (citations.length === 0) {
    return null
  }

  return (
    <section className="panel rail-section">
      <h2 className="section-heading">
        <FileText size={16} />
        引用
      </h2>
      <div className="citation-list">
        {citations.map((citation) => (
          <article className="citation-card" key={citation.chunk_id}>
            <p className="citation-quote">{citation.quote}</p>
            <div className="citation-source">
              <FileText size={14} />
              {citation.document_name} / {citation.chunk_id}
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}
