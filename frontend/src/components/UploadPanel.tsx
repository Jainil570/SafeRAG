import { useState, useCallback, useEffect } from 'react'
import {
  Upload,
  FileText,
  FileType2,
  File as FileIcon,
  CheckCircle2,
  AlertCircle,
  Loader2,
  X,
  Trash2,
  Search,
  MessageSquare,
  Plus,
} from 'lucide-react'
import {
  uploadDocument,
  fetchDocuments,
  deleteDocument,
  getErrorMessage,
} from '@/lib/api'
import type { BackendDocument } from '@/lib/api'
import type { Session } from '../App'

interface UploadPanelProps {
  sidebarTab: 'documents' | 'history'
  setSidebarTab: (tab: 'documents' | 'history') => void
  sessions: Session[]
  activeSessionId: string | null
  onSelectSession: (id: string) => void
  onDeleteSession: (id: string) => void
  onNewSession: () => void
}

/**
 * Upload panel — drag-and-drop file upload with live document management and chat history.
 */
export function UploadPanel({
  sidebarTab,
  setSidebarTab,
  sessions,
  activeSessionId,
  onSelectSession,
  onDeleteSession,
  onNewSession,
}: UploadPanelProps) {
  const [isDragging, setIsDragging] = useState(false)
  const [isUploading, setIsUploading] = useState(false)
  const [documents, setDocuments] = useState<BackendDocument[]>([])
  const [searchQuery, setSearchQuery] = useState('')
  const [uploadError, setUploadError] = useState<string | null>(null)

  // Fetch all documents from the backend
  const refreshDocuments = useCallback(async () => {
    try {
      const docs = await fetchDocuments()
      setDocuments(docs)
    } catch (error) {
      console.error('Failed to fetch documents:', error)
    }
  }, [])

  // Initial load
  useEffect(() => {
    refreshDocuments()
  }, [refreshDocuments])

  // Polling for processing documents
  useEffect(() => {
    const hasProcessing = documents.some((doc) => doc.status === 'processing')
    if (!hasProcessing) return

    const interval = setInterval(() => {
      refreshDocuments()
    }, 3000)

    return () => clearInterval(interval)
  }, [documents, refreshDocuments])

  // Handle file uploads
  const handleFile = useCallback(
    async (file: File) => {
      setIsUploading(true)
      setUploadError(null)

      try {
        await uploadDocument(file)
        await refreshDocuments()
      } catch (error: unknown) {
        const msg = getErrorMessage(error)
        setUploadError(msg)
      } finally {
        setIsUploading(false)
      }
    },
    [refreshDocuments],
  )

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      setIsDragging(false)
      const file = e.dataTransfer.files[0]
      if (file) handleFile(file)
    },
    [handleFile],
  )

  const onFileSelect = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0]
      if (file) handleFile(file)
      e.target.value = '' // reset so same file can be re-selected
    },
    [handleFile],
  )

  // Handle document deletion
  const handleDelete = async (documentId: string) => {
    if (!confirm('Are you sure you want to delete this document? All associated vector embeddings will be removed.')) {
      return
    }
    try {
      await deleteDocument(documentId)
      await refreshDocuments()
    } catch (error) {
      setUploadError(getErrorMessage(error))
    }
  }

  const getFileIcon = (filename: string) => {
    const ext = filename.split('.').pop()?.toLowerCase()
    if (ext === 'pdf') return <FileText className="w-4 h-4 text-rose-400" />
    if (ext === 'docx') return <FileType2 className="w-4 h-4 text-blue-400" />
    return <FileIcon className="w-4 h-4 text-emerald-400" />
  }

  const getExtBadge = (filename: string) => {
    const ext = filename.split('.').pop()?.toUpperCase() || 'FILE'
    const colors: Record<string, string> = {
      PDF: 'bg-rose-500/15 text-rose-400 border-rose-500/20',
      DOCX: 'bg-blue-500/15 text-blue-400 border-blue-500/20',
      TXT: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
    }
    return (
      <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${colors[ext] || 'bg-muted text-muted-foreground border-border'}`}>
        {ext}
      </span>
    )
  }

  // Filter documents by filename query
  const filteredDocs = documents.filter((doc) =>
    doc.filename.toLowerCase().includes(searchQuery.toLowerCase()),
  )

  return (
    <div className="space-y-4 flex flex-col h-full">
      {/* Tab Selector */}
      <div className="flex bg-secondary/50 rounded-lg p-0.5 border border-border/40 shrink-0">
        <button
          onClick={() => setSidebarTab('documents')}
          className={`flex-1 flex items-center justify-center gap-1.5 py-1.5 text-xs font-semibold rounded-md transition-all ${
            sidebarTab === 'documents'
              ? 'bg-background text-foreground shadow-sm'
              : 'text-muted-foreground hover:text-foreground'
          }`}
        >
          <Upload className="w-3.5 h-3.5" />
          Documents
        </button>
        <button
          onClick={() => setSidebarTab('history')}
          className={`flex-1 flex items-center justify-center gap-1.5 py-1.5 text-xs font-semibold rounded-md transition-all ${
            sidebarTab === 'history'
              ? 'bg-background text-foreground shadow-sm'
              : 'text-muted-foreground hover:text-foreground'
          }`}
        >
          <MessageSquare className="w-3.5 h-3.5" />
          History
        </button>
      </div>

      {sidebarTab === 'documents' ? (
        /* Document Panel Content */
        <div className="space-y-4 flex flex-col flex-1 min-h-0">
          {/* Drop zone */}
          <label
            onDragOver={(e) => {
              e.preventDefault()
              setIsDragging(true)
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={onDrop}
            className={`
              relative flex flex-col items-center justify-center
              w-full min-h-[110px] rounded-xl border-2 border-dashed
              cursor-pointer transition-all duration-200 shrink-0
              ${isDragging
                ? 'border-primary bg-primary/5 scale-[1.01]'
                : 'border-border hover:border-primary/50 hover:bg-secondary/40'
              }
              ${isUploading ? 'pointer-events-none opacity-60' : ''}
            `}
          >
            <input
              id="file-upload"
              type="file"
              accept=".pdf,.docx,.txt"
              className="sr-only"
              onChange={onFileSelect}
              disabled={isUploading}
            />

            {isUploading ? (
              <div className="flex flex-col items-center gap-2 py-4">
                <Loader2 className="w-7 h-7 text-primary animate-spin" />
                <span className="text-xs font-medium text-foreground">Processing document...</span>
                <span className="text-[10px] text-muted-foreground">Running safety scans & indexing</span>
              </div>
            ) : (
              <div className="flex flex-col items-center gap-2 py-4 px-4">
                <div className="w-10 h-10 rounded-full bg-secondary flex items-center justify-center border border-border shadow-sm">
                  <Upload className="w-5 h-5 text-muted-foreground" />
                </div>
                <div className="text-center">
                  <p className="text-xs text-foreground font-semibold">
                    Drag & drop or click to browse
                  </p>
                  <p className="text-[10px] text-muted-foreground mt-0.5">
                    PDF, DOCX, TXT • Up to 50 MB
                  </p>
                </div>
              </div>
            )}
          </label>

          {/* Error message */}
          {uploadError && (
            <div className="flex items-start gap-2.5 p-3 rounded-lg bg-destructive/10 border border-destructive/20 shadow-sm transition-all animate-in fade-in duration-200">
              <AlertCircle className="w-4 h-4 text-destructive mt-0.5 shrink-0" />
              <div className="flex-1">
                <p className="text-xs font-semibold text-destructive">Upload Error</p>
                <p className="text-[11px] text-destructive/90 mt-0.5">{uploadError}</p>
              </div>
              <button
                onClick={() => setUploadError(null)}
                className="shrink-0 text-destructive/70 hover:text-destructive transition-colors"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {/* Search Filter */}
          {documents.length > 0 && (
            <div className="relative shrink-0">
              <Search className="absolute left-3 top-2.5 w-3.5 h-3.5 text-muted-foreground" />
              <input
                type="text"
                placeholder="Search documents by name..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full bg-secondary/40 border border-border rounded-lg pl-9 pr-4 py-1.5 text-xs text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-primary/40 focus:border-primary/50 transition-all"
              />
            </div>
          )}

          {/* Document list */}
          <div className="flex-1 overflow-y-auto space-y-2 pr-1 min-h-0">
            {filteredDocs.length > 0 ? (
              filteredDocs.map((doc) => (
                <div
                  key={doc.document_id}
                  className={`
                    group flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg border transition-all duration-150
                    ${doc.status === 'failed'
                      ? 'bg-destructive/5 border-destructive/10'
                      : doc.status === 'processing'
                      ? 'bg-primary/5 border-primary/10 animate-pulse'
                      : 'bg-secondary/20 hover:bg-secondary/40 border-border/60 hover:border-border'
                    }
                  `}
                >
                  <div className="flex items-center gap-2.5 min-w-0 flex-1">
                    {doc.status === 'failed' ? (
                      <AlertCircle className="w-4 h-4 text-destructive shrink-0" />
                    ) : doc.status === 'processing' ? (
                      <Loader2 className="w-4 h-4 text-primary animate-spin shrink-0" />
                    ) : (
                      getFileIcon(doc.filename)
                    )}

                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-medium truncate text-foreground">
                        {doc.filename}
                      </p>
                      <p className="text-[10px] text-muted-foreground flex items-center gap-1.5 mt-0.5">
                        {doc.status === 'processing' && (
                          <span className="text-primary font-medium">Indexing...</span>
                        )}
                        {doc.status === 'completed' && (
                          <span>{doc.chunk_count} chunks</span>
                        )}
                        {doc.status === 'failed' && (
                          <span className="text-destructive font-medium truncate">
                            {doc.error || 'Indexing failed'}
                          </span>
                        )}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {getExtBadge(doc.filename)}
                    {doc.status === 'completed' && (
                      <CheckCircle2 className="w-3.5 h-3.5 text-primary shrink-0" />
                    )}
                    <button
                      onClick={() => handleDelete(doc.document_id)}
                      className="text-muted-foreground hover:text-destructive p-1 rounded-md hover:bg-secondary transition-all opacity-0 group-hover:opacity-100 focus:opacity-100"
                      title="Delete Document"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))
            ) : (
              documents.length > 0 && searchQuery && (
                <div className="text-center py-6 border border-dashed border-border rounded-lg">
                  <p className="text-xs text-muted-foreground">No matches found for "{searchQuery}"</p>
                </div>
              )
            )}

            {documents.length === 0 && (
              <div className="flex flex-col items-center justify-center py-12 px-4 border border-dashed border-border rounded-xl bg-secondary/10">
                <FileIcon className="w-8 h-8 text-muted-foreground/45 mb-2" />
                <p className="text-xs text-foreground font-semibold">No Documents Uploaded</p>
                <p className="text-[10px] text-muted-foreground text-center mt-1 max-w-[200px]">
                  Upload a document to start asking safe questions.
                </p>
              </div>
            )}
          </div>
        </div>
      ) : (
        /* Conversation History Panel Content */
        <div className="space-y-4 flex flex-col flex-1 min-h-0">
          <button
            onClick={onNewSession}
            className="w-full flex items-center justify-center gap-2 py-2 px-4 text-xs font-semibold text-primary-foreground bg-primary hover:bg-primary/80 rounded-lg shadow-sm hover:shadow transition-all shrink-0"
          >
            <Plus className="w-4 h-4" />
            New Conversation
          </button>

          <div className="flex-1 overflow-y-auto space-y-1.5 pr-1 min-h-0">
            {sessions.length > 0 ? (
              sessions.map((sess) => (
                <div
                  key={sess.id}
                  className={`
                    group flex items-center justify-between gap-2.5 px-3.5 py-2.5 rounded-lg border transition-all cursor-pointer
                    ${sess.id === activeSessionId
                      ? 'bg-primary/10 border-primary/20 text-foreground font-medium'
                      : 'bg-secondary/15 hover:bg-secondary/30 border-border/40 hover:border-border text-muted-foreground hover:text-foreground'
                    }
                  `}
                  onClick={() => onSelectSession(sess.id)}
                >
                  <div className="flex items-center gap-2 min-w-0 flex-1">
                    <MessageSquare className={`w-3.5 h-3.5 shrink-0 ${sess.id === activeSessionId ? 'text-primary' : 'text-muted-foreground'}`} />
                    <p className="text-xs truncate">{sess.title}</p>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation()
                      onDeleteSession(sess.id)
                    }}
                    className="text-muted-foreground hover:text-destructive p-1 rounded hover:bg-secondary transition-all opacity-0 group-hover:opacity-100 focus:opacity-100"
                    title="Delete Conversation"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            ) : (
              <div className="flex flex-col items-center justify-center py-12 px-4 border border-dashed border-border rounded-xl bg-secondary/10">
                <MessageSquare className="w-8 h-8 text-muted-foreground/45 mb-2" />
                <p className="text-xs text-foreground font-semibold">No Saved Chats</p>
                <p className="text-[10px] text-muted-foreground text-center mt-1 max-w-[200px]">
                  Chats will appear here once you send a message.
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
