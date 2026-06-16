import { useState, useEffect, useCallback } from 'react'
import { Layout } from './components/Layout'
import { UploadPanel } from './components/UploadPanel'
import { ChatPanel } from './components/ChatPanel'
import type { CitationItem, SafetyResult } from './lib/api'

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  chunksUsed?: number
  model?: string
  citations?: CitationItem[]
  confidence?: number
  safety?: SafetyResult
}

export interface Session {
  id: string
  title: string
  messages: Message[]
  created_at: number
}

function App() {
  // Mobile Tab Navigation: 'chat' or 'sidebar'
  const [activeMainTab, setActiveMainTab] = useState<'chat' | 'sidebar'>('chat')
  
  // Sidebar Tab Navigation: 'documents' or 'history'
  const [sidebarTab, setSidebarTab] = useState<'documents' | 'history'>('documents')

  // Conversation Sessions State
  const [sessions, setSessions] = useState<Session[]>(() => {
    const saved = localStorage.getItem('saferag_sessions')
    return saved ? JSON.parse(saved) : []
  })
  
  const [activeSessionId, setActiveSessionId] = useState<string | null>(() => {
    return localStorage.getItem('saferag_active_session_id')
  })

  // Persist sessions
  useEffect(() => {
    localStorage.setItem('saferag_sessions', JSON.stringify(sessions))
  }, [sessions])

  // Persist active session ID
  useEffect(() => {
    if (activeSessionId) {
      localStorage.setItem('saferag_active_session_id', activeSessionId)
    } else {
      localStorage.removeItem('saferag_active_session_id')
    }
  }, [activeSessionId])

  // Get active session
  const activeSession = sessions.find((s) => s.id === activeSessionId) || null

  // Start a new session
  const handleNewSession = useCallback(() => {
    const newSession: Session = {
      id: crypto.randomUUID(),
      title: 'New Conversation',
      messages: [],
      created_at: Date.now(),
    }
    setSessions((prev) => [newSession, ...prev])
    setActiveSessionId(newSession.id)
    setSidebarTab('history')
    setActiveMainTab('chat')
  }, [])

  // Delete a session
  const handleDeleteSession = useCallback((sessionId: string) => {
    setSessions((prev) => prev.filter((s) => s.id !== sessionId))
    if (activeSessionId === sessionId) {
      setActiveSessionId(null)
    }
  }, [activeSessionId])

  // Update messages in the active session
  const handleUpdateMessages = useCallback((updater: Message[] | ((prev: Message[]) => Message[])) => {
    if (!activeSessionId) {
      // Auto-create a session if none active
      const newId = crypto.randomUUID()
      const newSession: Session = {
        id: newId,
        title: 'New Conversation',
        messages: typeof updater === 'function' ? updater([]) : updater,
        created_at: Date.now(),
      }
      setSessions((prev) => [newSession, ...prev])
      setActiveSessionId(newId)
      return
    }

    setSessions((prev) =>
      prev.map((s) => {
        if (s.id === activeSessionId) {
          const newMessages = typeof updater === 'function' ? updater(s.messages) : updater
          // Auto-rename from first question if title is default
          let title = s.title
          if (s.title === 'New Conversation' && newMessages.length > 0) {
            const firstUserMsg = newMessages.find((m) => m.role === 'user')
            if (firstUserMsg) {
              title = firstUserMsg.content.slice(0, 30) + (firstUserMsg.content.length > 30 ? '...' : '')
            }
          }
          return { ...s, title, messages: newMessages }
        }
        return s
      }),
    )
  }, [activeSessionId])

  const handleSelectSession = useCallback((id: string) => {
    setActiveSessionId(id)
    setActiveMainTab('chat')
  }, [])

  return (
    <Layout
      activeMainTab={activeMainTab}
      setActiveMainTab={setActiveMainTab}
      uploadPanel={
        <UploadPanel
          sidebarTab={sidebarTab}
          setSidebarTab={setSidebarTab}
          sessions={sessions}
          activeSessionId={activeSessionId}
          onSelectSession={handleSelectSession}
          onDeleteSession={handleDeleteSession}
          onNewSession={handleNewSession}
        />
      }
      chatPanel={
        <ChatPanel
          activeSessionId={activeSessionId}
          messages={activeSession ? activeSession.messages : []}
          setMessages={handleUpdateMessages}
          onNewSession={handleNewSession}
        />
      }
    />
  )
}

export default App
