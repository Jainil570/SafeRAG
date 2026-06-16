/**
 * SafeRAG API Client.
 *
 * Handles all HTTP communication with the FastAPI backend.
 * Phase 2: Enhanced types with citations, confidence, and safety.
 */

import axios from 'axios'

const API_BASE_URL = 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,  // 2 minutes for LLM responses
})

/* ---------- Types ---------- */

export interface UploadResponse {
  document_id: string
  filename: string
  sha256: string
  chunk_count: number
  message: string
}

export interface CitationItem {
  source: string
  page: number | null
  relevance_score: number
  text_preview: string
}

export interface SafetyResult {
  input_safe: boolean
  output_safe: boolean
  category: string | null
}

export interface ChatResponse {
  answer: string
  chunks_used: number
  model: string
  citations: CitationItem[]
  confidence: number
  safety: SafetyResult
}

export interface HealthResponse {
  status: string
  version: string
}

/* ---------- API Calls ---------- */

/**
 * Upload a document file to the backend.
 */
export async function uploadDocument(file: File): Promise<UploadResponse> {
  const formData = new FormData()
  formData.append('file', file)

  const response = await api.post<UploadResponse>(
    '/api/documents/upload',
    formData,
    {
      headers: { 'Content-Type': 'multipart/form-data' },
    },
  )
  return response.data
}

/**
 * Ask a question about uploaded documents.
 */
export async function askQuestion(question: string): Promise<ChatResponse> {
  const response = await api.post<ChatResponse>('/api/chat', { question })
  return response.data
}

/**
 * Check backend health.
 */
export async function checkHealth(): Promise<HealthResponse> {
  const response = await api.get<HealthResponse>('/health')
  return response.data
}

export interface BackendDocument {
  document_id: string
  filename: string
  sha256: string
  status: 'processing' | 'completed' | 'failed'
  chunk_count: number
  created_at: number
  error: string | null
}

/**
 * Fetch all documents uploaded to the backend.
 */
export async function fetchDocuments(): Promise<BackendDocument[]> {
  const response = await api.get<BackendDocument[]>('/api/documents')
  return response.data
}

/**
 * Delete a document.
 */
export async function deleteDocument(documentId: string): Promise<void> {
  await api.delete(`/api/documents/${documentId}`)
}

export interface SystemSettings {
  llama_guard_enabled: boolean
  pii_detection_enabled: boolean
  secret_detection_enabled: boolean
  document_sanitization_enabled: boolean
  security_log_enabled: boolean
  similarity_threshold: number
  confidence_threshold: number
  prompt_injection_threshold: number
  app_version?: string
  llm_model?: string
  embedding_model?: string
}

/**
 * Fetch active system settings.
 */
export async function fetchSettings(): Promise<SystemSettings> {
  const response = await api.get<SystemSettings>('/api/settings')
  return response.data
}

/**
 * Update system settings dynamically.
 */
export async function updateSettings(settings: Partial<SystemSettings>): Promise<void> {
  await api.patch('/api/settings', settings)
}

/**
 * Extract error message from Axios errors.
 */
export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.response?.data?.detail) {
      return error.response.data.detail
    }
    if (error.response?.data?.error) {
      return error.response.data.error
    }
    if (error.message) {
      return error.message
    }
  }
  if (error instanceof Error) {
    return error.message
  }
  return 'An unexpected error occurred.'
}
