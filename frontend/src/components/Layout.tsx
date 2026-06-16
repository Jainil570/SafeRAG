import { Upload, MessageSquare, Shield } from 'lucide-react'
import type { ReactNode } from 'react'

interface LayoutProps {
  uploadPanel: ReactNode
  chatPanel: ReactNode
  activeMainTab: 'chat' | 'sidebar'
  setActiveMainTab: (tab: 'chat' | 'sidebar') => void
}

/**
 * Main application layout — responsive design inspired by premium SaaS layouts.
 * Left sidebar for uploads & history, main area for chat.
 */
export function Layout({
  uploadPanel,
  chatPanel,
  activeMainTab,
  setActiveMainTab,
}: LayoutProps) {
  return (
    <div className="flex flex-col md:flex-row h-screen w-screen overflow-hidden bg-background">
      {/* Mobile Top Navigation */}
      <div className="md:hidden flex items-center justify-between px-4 py-3 border-b border-border bg-[oklch(0.11_0.005_260)] shadow-md shrink-0">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-md bg-primary/15 flex items-center justify-center border border-primary/20">
            <Shield className="w-4 h-4 text-primary" />
          </div>
          <span className="font-semibold text-sm text-foreground tracking-tight">SafeRAG</span>
        </div>

        {/* Tab switchers on mobile */}
        <div className="flex gap-1.5">
          <button
            onClick={() => setActiveMainTab('sidebar')}
            className={`flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs transition-all ${
              activeMainTab === 'sidebar'
                ? 'bg-primary text-primary-foreground font-medium shadow-sm'
                : 'bg-secondary/40 text-muted-foreground hover:text-foreground border border-border/40'
            }`}
          >
            <Upload className="w-3 h-3" />
            Dashboard
          </button>
          <button
            onClick={() => setActiveMainTab('chat')}
            className={`flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs transition-all ${
              activeMainTab === 'chat'
                ? 'bg-primary text-primary-foreground font-medium shadow-sm'
                : 'bg-secondary/40 text-muted-foreground hover:text-foreground border border-border/40'
            }`}
          >
            <MessageSquare className="w-3 h-3" />
            Chat
          </button>
        </div>
      </div>

      {/* Sidebar — Upload & History Panel */}
      <aside
        className={`
          ${activeMainTab === 'sidebar' ? 'flex w-full flex-1' : 'hidden'}
          md:flex md:w-80 md:flex-initial flex-col border-r border-border bg-[oklch(0.11_0.005_260)] shrink-0
        `}
      >
        {/* Sidebar Header (hidden on mobile since we have Mobile Top Nav) */}
        <div className="hidden md:flex items-center gap-3 px-5 py-4 border-b border-border shrink-0">
          <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-primary/15 border border-primary/25">
            <Shield className="w-5 h-5 text-primary" />
          </div>
          <div>
            <h1 className="text-base font-semibold text-foreground tracking-tight">
              SafeRAG
            </h1>
            <p className="text-xs text-muted-foreground">Secure Local RAG</p>
          </div>
        </div>

        {/* Panel Content (Uploads & History) */}
        <div className="flex-1 overflow-y-auto p-4 min-h-0">
          {uploadPanel}
        </div>

        {/* Sidebar Footer */}
        <div className="px-5 py-3.5 border-t border-border/80 shrink-0">
          <div className="flex items-center gap-2.5 text-xs text-muted-foreground">
            <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse shadow-[0_0_8px_rgba(16,185,129,0.5)]" />
            <span>Local • 100% Offline Scans</span>
          </div>
        </div>
      </aside>

      {/* Main — Chat Panel */}
      <main
        className={`
          ${activeMainTab === 'chat' ? 'flex flex-1' : 'hidden'}
          md:flex md:flex-1 flex-col min-w-0 bg-background
        `}
      >
        {chatPanel}
      </main>
    </div>
  )
}
