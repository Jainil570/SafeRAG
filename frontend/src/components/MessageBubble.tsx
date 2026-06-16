import { useState } from 'react'
import { Bot, User, ChevronDown, ChevronUp, FileText, Shield, ShieldAlert } from 'lucide-react'
import type { CitationItem, SafetyResult } from '@/lib/api'

interface MessageBubbleProps {
  role: 'user' | 'assistant'
  content: string
  chunksUsed?: number
  model?: string
  citations?: CitationItem[]
  confidence?: number
  safety?: SafetyResult
}

/**
 * Get confidence level label and color.
 */
function getConfidenceInfo(confidence: number) {
  if (confidence >= 0.7) return { label: 'High', color: 'text-emerald-400 bg-emerald-500/15 border-emerald-500/20' }
  if (confidence >= 0.4) return { label: 'Medium', color: 'text-amber-400 bg-amber-500/15 border-amber-500/20' }
  return { label: 'Low', color: 'text-red-400 bg-red-500/15 border-red-500/20' }
}

/**
 * Message bubble — ChatGPT-style conversation message with Phase 2 enhancements.
 */
export function MessageBubble({
  role,
  content,
  chunksUsed,
  model,
  citations,
  confidence,
  safety,
}: MessageBubbleProps) {
  const isUser = role === 'user'
  const [citationsOpen, setCitationsOpen] = useState(false)
  const hasCitations = citations && citations.length > 0

  return (
    <div className={`group flex gap-4 px-4 py-6 ${isUser ? '' : 'bg-secondary/30'}`}>
      {/* Avatar */}
      <div
        className={`
          w-8 h-8 rounded-lg shrink-0 flex items-center justify-center
          ${isUser
            ? 'bg-[oklch(0.55_0.15_260)]'
            : 'bg-primary/20'
          }
        `}
      >
        {isUser ? (
          <User className="w-4 h-4 text-white" />
        ) : (
          <Bot className="w-4 h-4 text-primary" />
        )}
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0 space-y-2">
        <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
          {isUser ? 'You' : 'SafeRAG'}
        </p>
        <div className="text-sm leading-relaxed text-foreground whitespace-pre-wrap break-words">
          {content}
        </div>

        {/* Metadata for assistant messages */}
        {!isUser && (
          <div className="space-y-2 pt-1">
            {/* Badges row */}
            <div className="flex flex-wrap items-center gap-2">
              {confidence !== undefined && confidence > 0 && (
                <span className={`text-[10px] font-medium px-2 py-0.5 rounded border ${getConfidenceInfo(confidence).color}`}>
                  {getConfidenceInfo(confidence).label} confidence ({Math.round(confidence * 100)}%)
                </span>
              )}
              {chunksUsed !== undefined && (
                <span className="text-[10px] text-muted-foreground bg-secondary px-2 py-0.5 rounded">
                  {chunksUsed} chunks used
                </span>
              )}
              {model && (
                <span className="text-[10px] text-muted-foreground bg-secondary px-2 py-0.5 rounded">
                  {model}
                </span>
              )}
              {safety && (
                <span className={`text-[10px] px-2 py-0.5 rounded flex items-center gap-1 ${
                  safety.input_safe && safety.output_safe
                    ? 'text-emerald-400 bg-emerald-500/10'
                    : 'text-red-400 bg-red-500/10'
                }`}>
                  {safety.input_safe && safety.output_safe ? (
                    <Shield className="w-3 h-3" />
                  ) : (
                    <ShieldAlert className="w-3 h-3" />
                  )}
                  {safety.input_safe && safety.output_safe ? 'Safe' : `Flagged: ${safety.category}`}
                </span>
              )}
            </div>

            {/* Citations */}
            {hasCitations && (
              <div>
                <button
                  onClick={() => setCitationsOpen(!citationsOpen)}
                  className="flex items-center gap-1.5 text-[11px] text-primary/80 hover:text-primary transition-colors"
                >
                  <FileText className="w-3 h-3" />
                  {citations.length} source{citations.length !== 1 ? 's' : ''}
                  {citationsOpen ? (
                    <ChevronUp className="w-3 h-3" />
                  ) : (
                    <ChevronDown className="w-3 h-3" />
                  )}
                </button>

                {citationsOpen && (
                  <div className="mt-2 space-y-1.5">
                    {citations.map((cit, idx) => (
                      <div
                        key={idx}
                        className="text-[11px] px-3 py-2 rounded-lg bg-[oklch(0.15_0.005_260)] border border-border"
                      >
                        <div className="flex items-center gap-2 mb-1">
                          <span className="font-medium text-foreground">
                            {cit.source}
                          </span>
                          {cit.page && (
                            <span className="text-muted-foreground">
                              Page {cit.page}
                            </span>
                          )}
                          <span className={`ml-auto ${
                            cit.relevance_score > 0.5
                              ? 'text-emerald-400'
                              : cit.relevance_score > 0
                                ? 'text-amber-400'
                                : 'text-muted-foreground'
                          }`}>
                            {cit.relevance_score > 0
                              ? `${(cit.relevance_score * 100).toFixed(0)}% match`
                              : ''
                            }
                          </span>
                        </div>
                        {cit.text_preview && (
                          <p className="text-muted-foreground leading-relaxed line-clamp-2">
                            {cit.text_preview}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

/**
 * Typing indicator — animated dots shown while waiting for response.
 */
export function TypingIndicator() {
  return (
    <div className="flex gap-4 px-4 py-6 bg-secondary/30">
      <div className="w-8 h-8 rounded-lg shrink-0 flex items-center justify-center bg-primary/20">
        <Bot className="w-4 h-4 text-primary" />
      </div>
      <div className="flex-1 space-y-2">
        <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
          SafeRAG
        </p>
        <div className="flex items-center gap-1.5 pt-1">
          <div className="w-2 h-2 rounded-full bg-muted-foreground typing-dot" />
          <div className="w-2 h-2 rounded-full bg-muted-foreground typing-dot" />
          <div className="w-2 h-2 rounded-full bg-muted-foreground typing-dot" />
        </div>
      </div>
    </div>
  )
}
