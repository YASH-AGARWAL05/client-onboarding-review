export type Role = "client" | "reviewer"
export type Status = "draft" | "submitted" | "in_review" | "changes_requested" | "approved"

export interface User {
  id: string
  email: string
  display_name: string
  role: Role
  workspace_id: string
}

export interface Session { user: User; csrf_token: string }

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

export interface ApplicationPage { items: Application[]; total: number; limit: number; offset: number }
export interface Validation { can_submit: boolean; can_approve: boolean; blockers: string[] }
export interface Decision { action: string; from_status: Status; to_status: Status; reason: string | null; actor_name: string; created_at: string }

export class ApiError extends Error {
  constructor(message: string, public status: number, public blockers: string[] = []) { super(message) }
}

const baseUrl = import.meta.env.VITE_API_URL || "http://localhost:8000"
let csrfToken = ""
export function setCsrfToken(value: string) { csrfToken = value }

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = options.method || "GET"
  const headers = new Headers(options.headers)
  if (options.body) headers.set("Content-Type", "application/json")
  if (method !== "GET" && csrfToken) headers.set("X-CSRF-Token", csrfToken)
  let response: Response
  try {
    response = await fetch(`${baseUrl}${path}`, { ...options, credentials: "include", headers })
  } catch {
    throw new ApiError("The service could not be reached. Check that Docker is running, then try again.", 0)
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    const detail = body.detail
    const message = typeof detail === "string" ? detail : detail?.message || "The request could not be completed."
    throw new ApiError(message, response.status, detail?.blockers || [])
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

function json(method: string, body: unknown): RequestInit { return { method, body: JSON.stringify(body) } }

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
  logout: async () => { await request<void>("/auth/logout", { method: "POST" }); setCsrfToken("") },
  applications: (params: URLSearchParams) => request<ApplicationPage>(`/applications?${params.toString()}`),
  application: (id: string) => request<Application>(`/applications/${id}`),
  validation: (id: string) => request<Validation>(`/applications/${id}/validation`),
  decisions: (id: string) => request<Decision[]>(`/applications/${id}/decisions`),
  create: (fields: ApplicationFields) => request<Application>("/applications", json("POST", fields)),
  update: (id: string, fields: ApplicationFields, expected_version: number) => request<Application>(`/applications/${id}`, json("PATCH", { ...fields, expected_version })),
  transition: (id: string, action: "submit" | "begin-review" | "approve", expected_version: number) => request<Application>(`/applications/${id}/${action}`, json("POST", { expected_version })),
  requestChanges: (id: string, expected_version: number, reason: string) => request<Application>(`/applications/${id}/request-changes`, json("POST", { expected_version, reason })),
}
