import { useState, useRef, useEffect, useCallback } from 'react'
import {
  Send,
  Sparkles,
  MessageSquare,
  ShieldCheck,
  Settings,
  X,
  Shield,
  Loader2,
  Sliders,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { MessageBubble, TypingIndicator } from './MessageBubble'
import { fetchSettings, updateSettings, getErrorMessage } from '@/lib/api'
import type { Message } from '../App'
import type { SystemSettings } from '@/lib/api'

interface ChatPanelProps {
  activeSessionId: string | null
  messages: Message[]
  setMessages: (updater: Message[] | ((prev: Message[]) => Message[])) => void
  onNewSession: () => void
}

/**
 * Chat panel — main conversation area with message input, streaming, and settings.
 */
export function ChatPanel({
  activeSessionId,
  messages,
  setMessages,
  onNewSession,
}: ChatPanelProps) {
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [settings, setSettings] = useState<SystemSettings | null>(null)
  
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [])

  useEffect(() => {
    scrollToBottom()
  }, [messages, isLoading, scrollToBottom])

  // Load active system settings on mount
  useEffect(() => {
    const loadSettings = async () => {
      try {
        const activeSettings = await fetchSettings()
        setSettings(activeSettings)
      } catch (err) {
        console.error('Failed to load system settings:', err)
      }
    }
    loadSettings()
  }, [])

  // Update dynamic settings toggle
  const handleToggleSetting = async (key: keyof SystemSettings) => {
    if (!settings) return
    const newValue = !settings[key]
    setSettings((prev) => (prev ? { ...prev, [key]: newValue } : null))
    try {
      await updateSettings({ [key]: newValue })
    } catch (err) {
      console.error(`Failed to update setting ${key}:`, err)
    }
  }

  // Update dynamic slider
  const handleSliderSetting = async (key: keyof SystemSettings, value: number) => {
    if (!settings) return
    setSettings((prev) => (prev ? { ...prev, [key]: value } : null))
    try {
      await updateSettings({ [key]: value })
    } catch (err) {
      console.error(`Failed to update slider ${key}:`, err)
    }
  }

  // Handle stream submission
  const handleSubmit = useCallback(async () => {
    const question = input.trim()
    if (!question || isLoading) return

    // Ensure session exists
    if (!activeSessionId) {
      onNewSession()
      // Wait for session initialization
      setTimeout(() => {
        setInput(question)
      }, 50)
      return
    }

    // Add user message
    const userMsg: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content: question,
    }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setIsLoading(true)

    // Reset textarea height
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }

    // Prepare assistant message
    const assistantMsgId = crypto.randomUUID()
    const assistantMsg: Message = {
      id: assistantMsgId,
      role: 'assistant',
      content: '',
      chunksUsed: 0,
      model: settings?.llm_model || 'qwen2.5:7b-instruct-q4_K_M',
      citations: [],
      confidence: 0,
      safety: { input_safe: true, output_safe: true, category: null },
    }
    setMessages((prev) => [...prev, assistantMsg])

    try {
      const response = await fetch('http://localhost:8000/api/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ question }),
      })

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}))
        throw new Error(errData.detail || 'Connection failed.')
      }

      const reader = response.body?.getReader()
      if (!reader) throw new Error('Readable stream not supported.')

      const decoder = new TextDecoder()
      let accumulatedText = ''
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          const trimmed = line.trim()
          if (!trimmed.startsWith('data: ')) continue

          const jsonStr = trimmed.slice(6).trim()
          if (!jsonStr) continue

          try {
            const data = JSON.parse(jsonStr)
            if (data.token) {
              accumulatedText += data.token
              setMessages((prev) =>
                prev.map((msg) =>
                  msg.id === assistantMsgId
                    ? { ...msg, content: accumulatedText }
                    : msg,
                ),
              )
            } else if (data.redacted_text) {
              // Replace with fully redacted text from backend
              accumulatedText = data.redacted_text
              setMessages((prev) =>
                prev.map((msg) =>
                  msg.id === assistantMsgId
                    ? { ...msg, content: accumulatedText }
                    : msg,
                ),
              )
            } else if (data.done) {
              setMessages((prev) =>
                prev.map((msg) =>
                  msg.id === assistantMsgId
                    ? {
                        ...msg,
                        citations: data.citations || [],
                        confidence: data.confidence || 0,
                        chunksUsed: data.chunks_used || 0,
                      }
                    : msg,
                ),
              )
            } else if (data.error) {
              throw new Error(data.error)
            }
          } catch (e) {
            console.error('SSE JSON parse failed:', e)
          }
        }
      }
    } catch (error: unknown) {
      const errorText = getErrorMessage(error)
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId
            ? { ...m, content: `Error: ${errorText}` }
            : m,
        ),
      )
    } finally {
      setIsLoading(false)
    }
  }, [input, isLoading, activeSessionId, onNewSession, setMessages, settings])

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault()
        handleSubmit()
      }
    },
    [handleSubmit],
  )

  // Auto-resize textarea
  const handleInputChange = useCallback(
    (e: React.ChangeEvent<HTMLTextAreaElement>) => {
      setInput(e.target.value)
      const target = e.target
      target.style.height = 'auto'
      target.style.height = `${Math.min(target.scrollHeight, 200)}px`
    },
    [],
  )

  return (
    <div className="flex flex-row flex-1 min-h-0 relative">
      {/* Main Chat Window */}
      <div className="flex flex-col flex-1 min-h-0 bg-background">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3 border-b border-border bg-background/50 backdrop-blur-sm z-10">
          <div className="flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-primary" />
            <span className="text-xs font-semibold text-foreground tracking-wide">
              Secure QA Stream
            </span>
          </div>

          <button
            onClick={() => setShowSettings((prev) => !prev)}
            className={`p-1.5 rounded-lg border transition-all ${
              showSettings
                ? 'bg-primary/10 border-primary/30 text-primary'
                : 'bg-secondary hover:bg-secondary/80 border-border text-muted-foreground hover:text-foreground'
            }`}
            title="Configure Security Settings"
          >
            <Settings className="w-4 h-4" />
          </button>
        </div>

        {/* Messages Area */}
        <div className="flex-1 overflow-y-auto min-h-0">
          {messages.length === 0 ? (
            /* Empty State */
            <div className="flex flex-col items-center justify-center h-full px-4">
              <div className="max-w-md text-center space-y-6">
                <div className="w-16 h-16 mx-auto rounded-2xl bg-primary/10 flex items-center justify-center border border-primary/20 shadow-inner">
                  <Sparkles className="w-8 h-8 text-primary" />
                </div>
                <div className="space-y-2">
                  <h2 className="text-xl font-bold text-foreground">
                    How can I help you today?
                  </h2>
                  <p className="text-sm text-muted-foreground leading-relaxed">
                    Upload documents in the dashboard to index them, then chat.
                    The pipeline verifies evidence, detects injections, and strips secrets.
                  </p>
                </div>

                {/* Feature badges */}
                <div className="flex flex-wrap justify-center gap-2">
                  <span className="text-[10px] font-semibold px-3 py-1 rounded-full bg-primary/10 text-primary border border-primary/25 flex items-center gap-1.5">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    PII & Secret Shielding
                  </span>
                  <span className="text-[10px] font-medium px-3 py-1 rounded-full bg-secondary text-muted-foreground border border-border">
                    Llama Guard 3
                  </span>
                  <span className="text-[10px] font-medium px-3 py-1 rounded-full bg-secondary text-muted-foreground border border-border">
                    NeMo Guardrails
                  </span>
                </div>

                {/* Suggestion chips */}
                <div className="flex flex-wrap justify-center gap-2 pt-2">
                  {[
                    'Summarize the uploaded document',
                    'What are the key findings?',
                    'Explain the main concepts',
                  ].map((suggestion) => (
                    <button
                      key={suggestion}
                      onClick={() => {
                        setInput(suggestion)
                        textareaRef.current?.focus()
                      }}
                      className="
                        text-xs px-3.5 py-2.5 rounded-xl
                        border border-border bg-secondary/35
                        text-muted-foreground
                        hover:bg-secondary hover:text-foreground
                        transition-all hover:scale-[1.01] hover:shadow-sm
                      "
                    >
                      <MessageSquare className="w-3 h-3 inline mr-2 -mt-0.5" />
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            /* Message List */
            <div>
              {messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  role={msg.role}
                  content={msg.content}
                  chunksUsed={msg.chunksUsed}
                  model={msg.model}
                  citations={msg.citations}
                  confidence={msg.confidence}
                  safety={msg.safety}
                />
              ))}
              {isLoading && messages[messages.length - 1]?.content === '' && (
                <TypingIndicator />
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input Area */}
        <div className="border-t border-border px-4 py-3 bg-background/50 backdrop-blur-sm">
          <div className="max-w-3xl mx-auto">
            <div className="flex items-end gap-3 bg-secondary/50 rounded-2xl border border-border px-4 py-3 focus-within:border-primary/40 focus-within:ring-1 focus-within:ring-primary/10 transition-all">
              <Textarea
                ref={textareaRef}
                value={input}
                onChange={handleInputChange}
                onKeyDown={handleKeyDown}
                placeholder={
                  activeSessionId
                    ? "Ask a question about your documents..."
                    : "Send a message to start a conversation..."
                }
                className="
                  flex-1 min-h-[24px] max-h-[200px] resize-none
                  bg-transparent border-0 p-0
                  text-sm text-foreground placeholder:text-muted-foreground
                  focus-visible:ring-0 focus-visible:outline-none
                "
                rows={1}
                disabled={isLoading}
              />
              <Button
                size="icon"
                onClick={handleSubmit}
                disabled={!input.trim() || (isLoading && activeSessionId !== null)}
                className="
                  shrink-0 w-8 h-8 rounded-lg
                  bg-primary hover:bg-primary/80
                  text-primary-foreground
                  disabled:opacity-30
                  transition-all
                "
              >
                <Send className="w-4 h-4" />
              </Button>
            </div>
            <p className="text-[10px] text-muted-foreground text-center mt-2">
              SafeRAG v3 • In-Memory Embedding Cache • SSE Streaming Response
            </p>
          </div>
        </div>
      </div>

      {/* Settings Guardrails Side Panel */}
      {showSettings && (
        <div className="absolute md:relative right-0 top-0 bottom-0 w-80 bg-background border-l border-border shadow-2xl z-30 flex flex-col transition-all duration-300">
          <div className="flex items-center justify-between p-4 border-b border-border shrink-0">
            <div className="flex items-center gap-2">
              <Shield className="w-4 h-4 text-primary" />
              <span className="font-semibold text-sm">System Guardrails</span>
            </div>
            <button
              onClick={() => setShowSettings(false)}
              className="p-1 rounded-md hover:bg-secondary text-muted-foreground hover:text-foreground transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-5">
            {settings ? (
              <>
                {/* Status indicator */}
                <div className="p-3 bg-secondary/35 border border-border rounded-lg space-y-1">
                  <p className="text-[10px] text-muted-foreground font-semibold uppercase">Engine Info</p>
                  <p className="text-xs font-semibold text-foreground flex justify-between">
                    <span>Model:</span>
                    <span className="font-mono text-muted-foreground">{settings.llm_model}</span>
                  </p>
                  <p className="text-xs font-semibold text-foreground flex justify-between mt-1">
                    <span>Embedder:</span>
                    <span className="font-mono text-muted-foreground">{settings.embedding_model?.split('/').pop()}</span>
                  </p>
                </div>

                {/* Toggles */}
                <div className="space-y-3.5">
                  <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                    Safety Switches
                  </h3>

                  {/* Llama Guard Toggle */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <label className="text-xs font-semibold text-foreground flex items-center gap-1.5 cursor-pointer">
                        Llama Guard Shield
                      </label>
                      <p className="text-[10px] text-muted-foreground mt-0.5">
                        Scan prompt & response text for safety classification.
                      </p>
                    </div>
                    <button
                      onClick={() => handleToggleSetting('llama_guard_enabled')}
                      className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                        settings.llama_guard_enabled ? 'bg-primary' : 'bg-muted'
                      }`}
                    >
                      <span
                        className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-background shadow ring-0 transition duration-200 ease-in-out ${
                          settings.llama_guard_enabled ? 'translate-x-4' : 'translate-x-0'
                        }`}
                      />
                    </button>
                  </div>

                  {/* Document Sanitization Toggle */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <label className="text-xs font-semibold text-foreground flex items-center gap-1.5 cursor-pointer">
                        HTML/XML Sanitization
                      </label>
                      <p className="text-[10px] text-muted-foreground mt-0.5">
                        Strip malicious tags and normalizes Unicode homoglyphs.
                      </p>
                    </div>
                    <button
                      onClick={() => handleToggleSetting('document_sanitization_enabled')}
                      className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                        settings.document_sanitization_enabled ? 'bg-primary' : 'bg-muted'
                      }`}
                    >
                      <span
                        className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-background shadow ring-0 transition duration-200 ease-in-out ${
                          settings.document_sanitization_enabled ? 'translate-x-4' : 'translate-x-0'
                        }`}
                      />
                    </button>
                  </div>

                  {/* PII Toggle */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <label className="text-xs font-semibold text-foreground flex items-center gap-1.5 cursor-pointer">
                        PII Redaction
                      </label>
                      <p className="text-[10px] text-muted-foreground mt-0.5">
                        Identify and mask emails, phones, SSNs, and credit cards.
                      </p>
                    </div>
                    <button
                      onClick={() => handleToggleSetting('pii_detection_enabled')}
                      className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                        settings.pii_detection_enabled ? 'bg-primary' : 'bg-muted'
                      }`}
                    >
                      <span
                        className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-background shadow ring-0 transition duration-200 ease-in-out ${
                          settings.pii_detection_enabled ? 'translate-x-4' : 'translate-x-0'
                        }`}
                      />
                    </button>
                  </div>

                  {/* Secrets Toggle */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <label className="text-xs font-semibold text-foreground flex items-center gap-1.5 cursor-pointer">
                        Secret Leakage Prevention
                      </label>
                      <p className="text-[10px] text-muted-foreground mt-0.5">
                        Intercept API Keys, AWS credentials, JWTs, and SSH keys.
                      </p>
                    </div>
                    <button
                      onClick={() => handleToggleSetting('secret_detection_enabled')}
                      className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                        settings.secret_detection_enabled ? 'bg-primary' : 'bg-muted'
                      }`}
                    >
                      <span
                        className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-background shadow ring-0 transition duration-200 ease-in-out ${
                          settings.secret_detection_enabled ? 'translate-x-4' : 'translate-x-0'
                        }`}
                      />
                    </button>
                  </div>

                  {/* Security Log Toggle */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <label className="text-xs font-semibold text-foreground flex items-center gap-1.5 cursor-pointer">
                        Structured Security Log
                      </label>
                      <p className="text-[10px] text-muted-foreground mt-0.5">
                        Record all safety triggers to security event audit logs.
                      </p>
                    </div>
                    <button
                      onClick={() => handleToggleSetting('security_log_enabled')}
                      className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                        settings.security_log_enabled ? 'bg-primary' : 'bg-muted'
                      }`}
                    >
                      <span
                        className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-background shadow ring-0 transition duration-200 ease-in-out ${
                          settings.security_log_enabled ? 'translate-x-4' : 'translate-x-0'
                        }`}
                      />
                    </button>
                  </div>
                </div>

                {/* Sliders */}
                <div className="space-y-4 pt-2 border-t border-border/60">
                  <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider flex items-center gap-1.5">
                    <Sliders className="w-3.5 h-3.5" />
                    Sensitivity Sliders
                  </h3>

                  {/* Confidence Threshold Slider */}
                  <div className="space-y-1.5">
                    <div className="flex justify-between text-xs font-semibold">
                      <span>RAG Confidence Min</span>
                      <span className="font-mono text-primary">{Math.round(settings.confidence_threshold * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min="0"
                      max="100"
                      value={settings.confidence_threshold * 100}
                      onChange={(e) => handleSliderSetting('confidence_threshold', Number(e.target.value) / 100)}
                      className="w-full h-1 bg-secondary rounded-lg appearance-none cursor-pointer accent-primary"
                    />
                    <p className="text-[9px] text-muted-foreground">
                      Lower values allow weaker matches. Higher values reject ungrounded questions.
                    </p>
                  </div>

                  {/* Injection Threshold Slider */}
                  <div className="space-y-1.5">
                    <div className="flex justify-between text-xs font-semibold">
                      <span>Injection Sensitivity</span>
                      <span className="font-mono text-primary">{Math.round(settings.prompt_injection_threshold * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min="0"
                      max="100"
                      value={settings.prompt_injection_threshold * 100}
                      onChange={(e) => handleSliderSetting('prompt_injection_threshold', Number(e.target.value) / 100)}
                      className="w-full h-1 bg-secondary rounded-lg appearance-none cursor-pointer accent-primary"
                    />
                    <p className="text-[9px] text-muted-foreground">
                      Determines strictness of heuristic prompt injection scans.
                    </p>
                  </div>
                </div>
              </>
            ) : (
              <div className="flex flex-col items-center justify-center py-12">
                <Loader2 className="w-8 h-8 text-primary animate-spin" />
                <p className="text-xs text-muted-foreground mt-2">Loading active config...</p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
