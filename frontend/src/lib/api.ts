export type Role = "client" | "reviewer"
export type Status = "draft" | "submitted" | "in_review" | "changes_requested" | "approved"

export interface User {
  id: string
  email: string
  display_name: string
  role: Role
  workspace_id: string
}

export interface Session {
  user: User
  csrf_token: string
}

export interface ApplicationFields {
  company_name: string
  registration_number: string
  contact_name: string
  contact_email: string
  requested_service: string
  service_description: string
}

export interface Application extends ApplicationFields {
  id: string
  workspace_id: string
  client_id: string
  status: Status
  version: number
  demo_case: string | null
  created_at: string
  updated_at: string
}

export interface ApplicationPage {
  items: Application[]
  total: number
  limit: number
  offset: number
}
export interface Validation {
  can_submit: boolean
  can_approve: boolean
  blockers: string[]
  submit_blockers: string[]
  approval_blockers: string[]
}
export interface Decision {
  action: string
  from_status: Status
  to_status: Status
  reason: string | null
  actor_name: string
  created_at: string
}
export interface ExtractedField {
  field_name: string
  value: string
  source_excerpt: string
  page_number: number | null
  extraction_mode: string
}
export interface DocumentVersion {
  id: string
  document_type: "company_details" | "invoice"
  version: number
  is_current: boolean
  original_filename: string
  size_bytes: number
  status: "queued" | "processing" | "completed" | "failed"
  error_message: string | null
  processing_attempts: number
  created_at: string
  processed_at: string | null
  fields: ExtractedField[]
}
export interface ValidationFlag {
  id: string
  code: string
  message: string
  status: string
  active: boolean
  source_document_id: string | null
  comparison_document_id: string | null
  resolution_reason: string | null
  created_at: string
}
export interface ReviewerCorrection {
  id: string
  document_id: string
  field_name: string
  corrected_value: string
  reason: string
  actor_id: string
  created_at: string
}
export interface EvidenceSource {
  id?: string
  source_id: string
  source_kind: "policy" | "document" | "application"
  title: string
  heading: string
  version: number
  page_number: number | null
  application_id: string | null
  document_id: string | null
  excerpt: string
  content?: string
  score: number | null
}
export interface EvidenceSearch {
  sources: EvidenceSource[]
  retrieval_mode: "keyword" | "hybrid"
  semantic_available: boolean
  semantic_note: string | null
}
export interface AnswerClaim {
  kind: "policy" | "fact" | "judgment"
  text: string
  source_ids: string[]
  source_quotes: Record<string, string>
}
export interface CitedAnswer {
  status:
    | "generated"
    | "unavailable"
    | "missing_evidence"
    | "invalid_output"
    | "invalid_citations"
    | "provider_error"
  claims: AnswerClaim[]
  sources: EvidenceSource[]
  message: string
  model: string | null
  retrieval_mode: string
  tools_used?: string[]
}
export interface PolicySummary {
  slug: string
  version: number
  title: string
  created_at: string
}
export interface PolicyLibraryItem extends PolicySummary {
  content: string
  passage_count: number
  vector_count: number
  index_status: "indexed" | "not_indexed"
}
export interface DashboardSummary {
  total: number
  by_status: Record<Status, number>
  open_findings: number
  processing_documents: number
  unread_notifications: number
}
export interface Comment {
  id: string
  actor_name: string
  actor_role: Role
  body: string
  created_at: string
}
export interface ActivityEvent {
  id: string
  event_type: string
  detail: string
  actor_name: string
  created_at: string
}
export interface Notification {
  id: string
  application_id: string
  event_type: string
  title: string
  body: string
  read_at: string | null
  created_at: string
}
export interface ProposedAction {
  id: string
  application_id: string
  kind: "request_changes" | "create_review_task"
  arguments: Record<string, string>
  expected_version: number
  status: string
  result: Record<string, string | number> | null
  expires_at: string
  created_at: string
}
export interface ReviewTask {
  id: string
  title: string
  description: string
  status: string
  created_at: string
}

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public blockers: string[] = [],
  ) {
    super(message)
  }
}

const baseUrl = import.meta.env.VITE_API_URL || "http://localhost:8000"
let csrfToken = ""
export function setCsrfToken(value: string) {
  csrfToken = value
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = options.method || "GET"
  const headers = new Headers(options.headers)
  if (options.body && !(options.body instanceof FormData))
    headers.set("Content-Type", "application/json")
  if (method !== "GET" && csrfToken) headers.set("X-CSRF-Token", csrfToken)
  let response: Response
  try {
    response = await fetch(`${baseUrl}${path}`, { ...options, credentials: "include", headers })
  } catch {
    throw new ApiError(
      "The service could not be reached. Check that Docker is running, then try again.",
      0,
    )
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    const detail = body.detail
    const message =
      typeof detail === "string" ? detail : detail?.message || "The request could not be completed."
    throw new ApiError(message, response.status, detail?.blockers || [])
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

function json(method: string, body: unknown): RequestInit {
  return { method, body: JSON.stringify(body) }
}

export const api = {
  login: async (email: string, password: string) => {
    const session = await request<Session>("/auth/login", json("POST", { email, password }))
    setCsrfToken(session.csrf_token)
    return session
  },
  me: async () => {
    const session = await request<Session>("/auth/me")
    setCsrfToken(session.csrf_token)
    return session
  },
  logout: async () => {
    await request<void>("/auth/logout", { method: "POST" })
    setCsrfToken("")
  },
  applications: (params: URLSearchParams) =>
    request<ApplicationPage>(`/applications?${params.toString()}`),
  application: (id: string) => request<Application>(`/applications/${id}`),
  validation: (id: string) => request<Validation>(`/applications/${id}/validation`),
  decisions: (id: string) => request<Decision[]>(`/applications/${id}/decisions`),
  create: (fields: ApplicationFields) =>
    request<Application>("/applications", json("POST", fields)),
  update: (id: string, fields: ApplicationFields, expected_version: number) =>
    request<Application>(`/applications/${id}`, json("PATCH", { ...fields, expected_version })),
  transition: (
    id: string,
    action: "submit" | "begin-review" | "approve",
    expected_version: number,
  ) => request<Application>(`/applications/${id}/${action}`, json("POST", { expected_version })),
  requestChanges: (id: string, expected_version: number, reason: string) =>
    request<Application>(
      `/applications/${id}/request-changes`,
      json("POST", { expected_version, reason }),
    ),
  documents: (id: string) => request<DocumentVersion[]>(`/applications/${id}/documents`),
  flags: (id: string) => request<ValidationFlag[]>(`/applications/${id}/flags`),
  corrections: (id: string) => request<ReviewerCorrection[]>(`/applications/${id}/corrections`),
  uploadDocument: (id: string, document_type: string, expected_version: number, file: File) => {
    const body = new FormData()
    body.set("document_type", document_type)
    body.set("expected_version", String(expected_version))
    body.set("file", file)
    return request<DocumentVersion>(`/applications/${id}/documents`, { method: "POST", body })
  },
  retryDocument: (id: string) =>
    request<DocumentVersion>(`/documents/${id}/retry`, { method: "POST" }),
  resolveFlag: (
    applicationId: string,
    flagId: string,
    expected_version: number,
    status: string,
    reason: string,
  ) =>
    request<{ id: string }>(
      `/applications/${applicationId}/flags/${flagId}/resolve`,
      json("POST", { expected_version, status, reason }),
    ),
  addCorrection: (
    applicationId: string,
    expected_version: number,
    document_id: string,
    field_name: string,
    corrected_value: string,
    reason: string,
  ) =>
    request<ReviewerCorrection>(
      `/applications/${applicationId}/corrections`,
      json("POST", { expected_version, document_id, field_name, corrected_value, reason }),
    ),
  downloadDocument: async (id: string, filename: string) => {
    const response = await fetch(`${baseUrl}/documents/${id}/download`, { credentials: "include" })
    if (!response.ok) throw new ApiError("Document download failed", response.status)
    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement("a")
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  },
  evidenceCapabilities: () =>
    request<{ generation_available: boolean; semantic_configured: boolean; message: string }>(
      "/evidence/capabilities",
    ),
  policies: () => request<PolicySummary[]>("/policies"),
  searchEvidence: (q: string, applicationId: string, scope: "all" | "policy" | "documents") =>
    request<EvidenceSearch>(
      `/evidence/search?${new URLSearchParams({ q, application_id: applicationId, scope }).toString()}`,
    ),
  evidenceSource: (sourceId: string) =>
    request<EvidenceSource>(`/evidence/sources/${encodeURIComponent(sourceId)}`),
  askQuestion: (applicationId: string, question: string) =>
    request<CitedAnswer>(`/applications/${applicationId}/answers`, json("POST", { question })),
  dashboardSummary: () => request<DashboardSummary>("/dashboard/summary"),
  comments: (applicationId: string) =>
    request<Comment[]>(`/applications/${applicationId}/comments`),
  addComment: (applicationId: string, body: string) =>
    request<Comment>(`/applications/${applicationId}/comments`, json("POST", { body })),
  activity: (applicationId: string) =>
    request<ActivityEvent[]>(`/applications/${applicationId}/activity`),
  notifications: (unreadOnly = false) =>
    request<Notification[]>(
      `/notifications?${new URLSearchParams({ unread_only: String(unreadOnly) })}`,
    ),
  markNotificationRead: (id: string) =>
    request<{ id: string; read_at: string }>(`/notifications/${id}/read`, { method: "POST" }),
  markAllNotificationsRead: () =>
    request<{ updated: number }>("/notifications/read-all", { method: "POST" }),
  policyLibrary: () => request<PolicyLibraryItem[]>("/policies/library"),
  proposals: (applicationId: string) =>
    request<ProposedAction[]>(`/applications/${applicationId}/proposals`),
  proposeChanges: (applicationId: string, expected_version: number, reason: string) =>
    request<ProposedAction>(
      `/applications/${applicationId}/proposals`,
      json("POST", {
        kind: "request_changes",
        expected_version,
        reason,
        idempotency_key: crypto.randomUUID(),
      }),
    ),
  suggestChanges: (applicationId: string) =>
    request<ProposedAction>(`/applications/${applicationId}/suggest-request-changes`, {
      method: "POST",
    }),
  proposeTask: (
    applicationId: string,
    expected_version: number,
    title: string,
    description: string,
  ) =>
    request<ProposedAction>(
      `/applications/${applicationId}/proposals`,
      json("POST", {
        kind: "create_review_task",
        expected_version,
        title,
        description,
        idempotency_key: crypto.randomUUID(),
      }),
    ),
  confirmProposal: (id: string) =>
    request<ProposedAction>(`/proposals/${id}/confirm`, { method: "POST" }),
  rejectProposal: (id: string) =>
    request<ProposedAction>(`/proposals/${id}/reject`, { method: "POST" }),
  reviewTasks: (applicationId: string) =>
    request<ReviewTask[]>(`/applications/${applicationId}/review-tasks`),
}
