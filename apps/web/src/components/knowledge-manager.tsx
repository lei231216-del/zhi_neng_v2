'use client'

import { Database, FilePlus2, Loader2, RefreshCw } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ingestKnowledgeDocument, listKnowledgeDocuments } from '@/lib/api'
import type { KnowledgeDocumentSummary } from '@/lib/types'

const defaultPolicyText = '加班调休需要在三个工作日内提交调休申请，并关联加班记录。'

export function KnowledgeManager() {
  const [documents, setDocuments] = useState<KnowledgeDocumentSummary[]>([])
  const [filename, setFilename] = useState('加班调休制度.md')
  const [text, setText] = useState(defaultPolicyText)
  const [isLoading, setIsLoading] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function refreshDocuments() {
    setIsLoading(true)
    setError(null)

    try {
      setDocuments(await listKnowledgeDocuments())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Knowledge document list failed')
    } finally {
      setIsLoading(false)
    }
  }

  async function handleSubmit() {
    setIsSubmitting(true)
    setError(null)

    try {
      const document = await ingestKnowledgeDocument({ filename, text })
      setDocuments((currentDocuments) => [
        document,
        ...currentDocuments.filter((item) => item.document_id !== document.document_id),
      ])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Knowledge document ingest failed')
    } finally {
      setIsSubmitting(false)
    }
  }

  useEffect(() => {
    void refreshDocuments()
  }, [])

  return (
    <section className="panel rail-section knowledge-manager">
      <div className="knowledge-header">
        <h2 className="section-heading">
          <Database size={16} />
          知识库
        </h2>
        <button
          aria-label="刷新知识库文档"
          className="icon-button"
          disabled={isLoading}
          onClick={() => void refreshDocuments()}
          type="button"
        >
          {isLoading ? <Loader2 size={15} /> : <RefreshCw size={15} />}
        </button>
      </div>

      <div className="knowledge-form">
        <input
          className="text-input"
          onChange={(event) => setFilename(event.target.value)}
          placeholder="制度文件名"
          value={filename}
        />
        <textarea
          className="knowledge-textarea"
          onChange={(event) => setText(event.target.value)}
          rows={5}
          value={text}
        />
        <button
          className="primary-button full-width"
          disabled={isSubmitting || filename.trim().length === 0 || text.trim().length === 0}
          onClick={() => void handleSubmit()}
          type="button"
        >
          {isSubmitting ? <Loader2 size={16} /> : <FilePlus2 size={16} />}
          索引制度
        </button>
      </div>

      {error && <div className="inline-error">{error}</div>}

      <div className="knowledge-list">
        {documents.map((document) => (
          <div className="knowledge-document" key={document.document_id}>
            <div>
              <strong>{document.filename}</strong>
              <span>{document.chunk_count} chunks</span>
            </div>
            <span className="badge executed">{document.status}</span>
          </div>
        ))}
      </div>
    </section>
  )
}
