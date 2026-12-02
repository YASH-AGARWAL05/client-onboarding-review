import { useEffect, useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ArrowLeft, ArrowRight, FileText, Layers3, LogOut, Plus, Search } from "lucide-react"
import {
  Link,
  Navigate,
  NavLink,
  Outlet,
  Route,
  Routes,
  useNavigate,
  useOutletContext,
  useParams,
  useSearchParams,
} from "react-router"
import { Button, buttonVariants } from "@/components/ui/button"
import { DocumentsPanel } from "@/DocumentsPanel"
import { EvidencePanel } from "@/EvidencePanel"
import { DiscussionPanel } from "@/DiscussionPanel"
import { NotificationsPage } from "@/NotificationsPage"
import { PolicyLibraryPage } from "@/PolicyLibraryPage"
import { ProposedActionsPanel } from "@/ProposedActionsPanel"
import {
  api,
  ApiError,
  type Application,
  type ApplicationFields,
  type Decision,
  type Session,
  type Status,
} from "@/lib/api"

const statusLabels: Record<Status, string> = {
  draft: "Draft",
  submitted: "Submitted",
  in_review: "In review",
  changes_requested: "Changes requested",
  approved: "Approved",
}
const emptyFields: ApplicationFields = {
  company_name: "",
  registration_number: "",
  contact_name: "",
  contact_email: "",
  requested_service: "",
  service_description: "",
}
const fieldNames: { key: keyof ApplicationFields; label: string; required?: boolean }[] = [
  { key: "company_name", label: "Company name", required: true },
  { key: "registration_number", label: "Company registration number", required: true },
  { key: "contact_name", label: "Contact name", required: true },
  { key: "contact_email", label: "Contact email", required: true },
  { key: "requested_service", label: "Requested service", required: true },
  { key: "service_description", label: "Short service description", required: true },
]

function setTitle(title: string) {
  document.title = `${title} · Intake`
}
function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(value),
  )
}
function StatusBadge({ status }: { status: Status }) {
  return <span className={`status status-${status}`}>{statusLabels[status]}</span>
}
function ErrorNotice({ error }: { error: unknown }) {
  if (!error) return null
  const apiError =
    error instanceof ApiError ? error : new ApiError("Something went wrong. Please try again.", 0)
  return (
    <div className="notice error" role="alert">
      <strong>{apiError.message}</strong>
      {apiError.blockers.length > 0 && (
        <ul>
          {apiError.blockers.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
    </div>
  )
}
function Loading() {
  return (
    <div className="state-panel" role="status">
      Loading Intake…
    </div>
  )
}

function Login() {
  useEffect(() => setTitle("Sign in"), [])
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [visible, setVisible] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    if (!email.trim() || !password) {
      setError(new ApiError("Enter your email and password.", 400))
      return
    }
    setBusy(true)
    try {
      const session = await api.login(email, password)
      queryClient.setQueryData(["session"], session)
      navigate(session.user.role === "reviewer" ? "/review" : "/applications", { replace: true })
    } catch (cause) {
      setPassword("")
      setError(cause)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="login-page">
      <div className="login-brand">
        <span className="brand-mark">
          <Layers3 size={18} />
        </span>
        <strong>Intake</strong>
        <span>Client onboarding and review</span>
      </div>
      <main className="login-card">
        <p className="eyebrow">FICTIONAL CONSULTANCY DEMO</p>
        <h1>Sign in to Intake</h1>
        <p className="muted">
          Use a seeded local demo account to explore the fictional onboarding workflow.
        </p>
        <form noValidate onSubmit={submit} className="form-stack">
          <ErrorNotice error={error} />
          <label htmlFor="login-email">Email address</label>
          <input
            id="login-email"
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <label htmlFor="login-password">Password</label>
          <div className="password-wrap">
            <input
              id="login-password"
              type={visible ? "text" : "password"}
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <button
              type="button"
              onClick={() => setVisible(!visible)}
              aria-label={visible ? "Hide password" : "Show password"}
            >
              {visible ? "Hide" : "Show"}
            </button>
          </div>
          <Button type="submit" disabled={busy} className="wide-button">
            {busy ? "Signing in…" : "Sign in"}
          </Button>
        </form>
        <div className="demo-accounts">
          <h2>Demo accounts</h2>
          <p>
            All accounts use <code>DemoPass!2026</code>. Demo seeding must be run before sign in.
          </p>
          <button
            type="button"
            onClick={() => {
              setEmail("alex@northstar.example.test")
              setPassword("DemoPass!2026")
            }}
          >
            Use Alex’s client account
          </button>
          <button
            type="button"
            onClick={() => {
              setEmail("morgan@brightline.example.test")
              setPassword("DemoPass!2026")
            }}
          >
            Use Morgan’s client account
          </button>
          <button
            type="button"
            onClick={() => {
              setEmail("reviewer@intake.example.test")
              setPassword("DemoPass!2026")
            }}
          >
            Use reviewer account
          </button>
        </div>
      </main>
    </div>
  )
}

function Protected() {
  const session = useQuery({
    queryKey: ["session"],
    queryFn: api.me,
    retry: false,
    staleTime: 60_000,
  })
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [signingOut, setSigningOut] = useState(false)
  const [logoutError, setLogoutError] = useState<unknown>(null)
  const summary = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: api.dashboardSummary,
    enabled: !!session.data,
    refetchInterval: 30_000,
  })
  if (session.isPending) return <Loading />
  if (session.error instanceof ApiError && session.error.status === 401)
    return <Navigate to="/login" replace />
  if (session.error || !session.data)
    return (
      <div className="state-panel">
        <ErrorNotice error={session.error} />
        <Button onClick={() => session.refetch()}>Try again</Button>
      </div>
    )
  async function signOut() {
    setSigningOut(true)
    try {
      await api.logout()
      queryClient.clear()
      navigate("/login", { replace: true })
    } catch (cause) {
      setLogoutError(cause)
      setSigningOut(false)
    }
  }
  const user = session.data.user
  return (
    <div className="app-frame">
      <header className="topbar">
        <Link to={user.role === "reviewer" ? "/review" : "/applications"} className="brand-link">
          <span className="brand-mark">
            <Layers3 size={18} />
          </span>
          <strong>Intake</strong>
        </Link>
        <span className="topbar-caption">Client onboarding and review</span>
        <div className="header-right">
          <span className="user-name">
            {user.display_name}
            <small>{user.role === "reviewer" ? "Reviewer" : "Client"}</small>
          </span>
          <Button variant="ghost" size="sm" onClick={signOut} disabled={signingOut}>
            <LogOut size={15} /> Sign out
          </Button>
        </div>
      </header>
      <div className="app-body">
        <nav className="side-nav" aria-label="Main navigation">
          <p className="nav-label">WORKSPACE</p>
          <NavLink
            to={user.role === "reviewer" ? "/review" : "/applications"}
            end
            className={({ isActive }) => (isActive ? "nav-item active" : "nav-item")}
          >
            <FileText size={17} />
            {user.role === "reviewer" ? "Review queue" : "My applications"}
          </NavLink>
          {user.role === "client" && (
            <NavLink
              to="/applications/new"
              className={({ isActive }) => (isActive ? "nav-item active" : "nav-item")}
            >
              <Plus size={17} />
              New application
            </NavLink>
          )}
          <NavLink
            to="/notifications"
            className={({ isActive }) => (isActive ? "nav-item active" : "nav-item")}
          >
            <span className="nav-icon">
              <FileText size={17} />
            </span>
            Notifications
            {summary.data && summary.data.unread_notifications > 0 && (
              <span
                className="nav-count"
                aria-label={`${summary.data.unread_notifications} unread`}
              >
                {summary.data.unread_notifications}
              </span>
            )}
          </NavLink>
          <NavLink
            to="/policies"
            className={({ isActive }) => (isActive ? "nav-item active" : "nav-item")}
          >
            <Layers3 size={17} />
            Policy library
          </NavLink>
          <p className="nav-foot">Fictional demo workspace</p>
        </nav>
        <main className="workspace">
          <ErrorNotice error={logoutError} />
          <Outlet context={session.data} />
        </main>
      </div>
    </div>
  )
}
function useSession() {
  return useOutletContext<Session>()
}

function ApplicationList({ reviewer = false }: { reviewer?: boolean }) {
  const session = useSession()
  const [params, setParams] = useSearchParams()
  const [queryInput, setQueryInput] = useState(params.get("q") || "")
  const page = Math.max(0, Number(params.get("page") || "0") || 0)
  const status = params.get("status") || ""
  const q = params.get("q") || ""
  const sort = params.get("sort") || "updated"
  const direction = params.get("direction") || "desc"
  const summary = useQuery({ queryKey: ["dashboard-summary"], queryFn: api.dashboardSummary })
  const limit = 10
  const search = new URLSearchParams({ limit: String(limit), offset: String(page * limit) })
  if (status) search.set("status", status)
  if (q) search.set("q", q)
  search.set("sort", sort)
  search.set("direction", direction)
  const result = useQuery({
    queryKey: ["applications", reviewer, page, status, q, sort, direction],
    queryFn: () => api.applications(search),
  })
  useEffect(() => setTitle(reviewer ? "Review queue" : "My applications"), [reviewer])
  useEffect(() => setQueryInput(q), [q])
  if (
    (reviewer && session.user.role !== "reviewer") ||
    (!reviewer && session.user.role !== "client")
  )
    return <Forbidden />
  function changeParams(next: Record<string, string>) {
    setParams((previous) => {
      const copy = new URLSearchParams(previous)
      Object.entries(next).forEach(([key, value]) =>
        value ? copy.set(key, value) : copy.delete(key),
      )
      return copy
    })
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">{reviewer ? "REVIEW WORKSPACE" : "CLIENT WORKSPACE"}</p>
          <h1>{reviewer ? "Review queue" : "My applications"}</h1>
          <p className="muted">
            {reviewer
              ? "Open an application to begin review or request changes."
              : "Create a draft and track the status of your applications."}
          </p>
        </div>
        {!reviewer && (
          <Link className={buttonVariants()} to="/applications/new">
            <Plus size={16} /> New application
          </Link>
        )}
      </div>
      {summary.data && (
        <section className="dashboard-summary" aria-label="Application counts">
          <div className="metric-card">
            <strong>{summary.data.total}</strong>
            <span>Applications</span>
          </div>
          {Object.entries(statusLabels).map(([value, label]) => (
            <button
              type="button"
              className={`metric-card ${status === value ? "selected" : ""}`}
              key={value}
              onClick={() => changeParams({ status: status === value ? "" : value, page: "" })}
            >
              <strong>{summary.data!.by_status[value as Status]}</strong>
              <span>{label}</span>
            </button>
          ))}
          <div className="metric-note">
            {summary.data.open_findings} open findings · {summary.data.processing_documents}{" "}
            processing documents
          </div>
        </section>
      )}
      <section className="content-card list-card">
        <div className="list-toolbar">
          <form
            noValidate
            onSubmit={(event) => {
              event.preventDefault()
              changeParams({ q: queryInput.trim(), page: "" })
            }}
            className="search-form"
          >
            <label className="sr-only" htmlFor="application-search">
              Search applications
            </label>
            <Search size={16} />
            <input
              id="application-search"
              placeholder="Search company or registration"
              value={queryInput}
              onChange={(event) => setQueryInput(event.target.value)}
            />
            <button type="submit">Search</button>
            {queryInput && (
              <button
                type="button"
                onClick={() => {
                  setQueryInput("")
                  changeParams({ q: "", page: "" })
                  document.getElementById("application-search")?.focus()
                }}
                aria-label="Clear search"
              >
                ×
              </button>
            )}
          </form>
          <label className="filter-label">
            Status{" "}
            <select
              value={status}
              onChange={(event) => changeParams({ status: event.target.value, page: "" })}
            >
              <option value="">All statuses</option>
              {Object.entries(statusLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label className="filter-label">
            Sort by{" "}
            <select
              value={sort}
              onChange={(event) => changeParams({ sort: event.target.value, page: "" })}
            >
              <option value="updated">Last updated</option>
              <option value="company">Company</option>
              <option value="status">Status</option>
            </select>
          </label>
          <label className="filter-label">
            Direction{" "}
            <select
              value={direction}
              onChange={(event) => changeParams({ direction: event.target.value, page: "" })}
            >
              <option value="desc">Descending</option>
              <option value="asc">Ascending</option>
            </select>
          </label>
        </div>
        {result.isPending ? (
          <div className="list-state" role="status">
            Loading applications…
          </div>
        ) : result.error ? (
          <div className="list-state">
            <ErrorNotice error={result.error} />
            <Button variant="outline" onClick={() => result.refetch()}>
              Try again
            </Button>
          </div>
        ) : result.data.items.length === 0 ? (
          <div className="list-state">
            <strong>{q || status ? "No matching applications" : "No applications yet"}</strong>
            <p>
              {q || status
                ? "Clear the search or status filter to see more."
                : reviewer
                  ? "Submitted applications will appear here."
                  : "Create your first draft to get started."}
            </p>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Company</th>
                  <th scope="col">Service</th>
                  <th scope="col">Status</th>
                  <th scope="col">Updated</th>
                  <th scope="col">
                    <span className="sr-only">Open</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {result.data.items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <strong>{item.company_name || "Untitled draft"}</strong>
                      <small>{item.registration_number || "No registration number"}</small>
                    </td>
                    <td>{item.requested_service || "Not specified"}</td>
                    <td>
                      <StatusBadge status={item.status} />
                    </td>
                    <td>{formatDate(item.updated_at)}</td>
                    <td>
                      <Link
                        className="row-link"
                        to={`/applications/${item.id}`}
                        aria-label={`Open ${item.company_name || "untitled draft"}`}
                      >
                        <ArrowRight size={18} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {result.data && (
          <div className="pagination">
            <span>
              {result.data.total === 0
                ? "0 results"
                : `${page * limit + 1}–${Math.min((page + 1) * limit, result.data.total)} of ${result.data.total}`}
            </span>
            <div>
              <Button
                variant="outline"
                size="sm"
                disabled={page === 0}
                onClick={() => changeParams({ page: String(page - 1) })}
              >
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={(page + 1) * limit >= result.data.total}
                onClick={() => changeParams({ page: String(page + 1) })}
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </section>
    </>
  )
}

function ApplicationForm({ initial }: { initial?: Application }) {
  const session = useSession()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [fields, setFields] = useState<ApplicationFields>(() =>
    initial
      ? (Object.fromEntries(
          Object.keys(emptyFields).map((key) => [key, initial[key as keyof ApplicationFields]]),
        ) as unknown as ApplicationFields)
      : emptyFields,
  )
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => setTitle(initial ? "Edit application" : "New application"), [initial])
  if (session.user.role !== "client") return <Forbidden />
  if (initial && !["draft", "changes_requested"].includes(initial.status))
    return <Forbidden message="This application is read-only in its current state." />
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const saved = initial
        ? await api.update(initial.id, fields, initial.version)
        : await api.create(fields)
      await queryClient.invalidateQueries({ queryKey: ["applications"] })
      navigate(`/applications/${saved.id}`)
    } catch (cause) {
      setError(cause)
    } finally {
      setBusy(false)
    }
  }
  return (
    <>
      <Link className="back-link" to={initial ? `/applications/${initial.id}` : "/applications"}>
        <ArrowLeft size={16} /> Back to applications
      </Link>
      <div className="page-heading">
        <div>
          <p className="eyebrow">CLIENT APPLICATION</p>
          <h1>{initial ? "Edit application" : "New application"}</h1>
          <p className="muted">
            Save your information as a draft. Add your documents after saving the application.
          </p>
        </div>
      </div>
      <form noValidate onSubmit={submit} className="content-card application-form">
        <ErrorNotice error={error} />
        <div className="field-grid">
          {fieldNames.map(({ key, label, required }) => (
            <div className={key === "service_description" ? "field field-wide" : "field"} key={key}>
              <label htmlFor={key}>
                {label}
                {required && <span className="required"> Required for submission</span>}
              </label>
              {key === "service_description" ? (
                <textarea
                  className="resize-none"
                  id={key}
                  maxLength={2000}
                  rows={4}
                  value={fields[key]}
                  onChange={(event) => setFields({ ...fields, [key]: event.target.value })}
                />
              ) : (
                <input
                  id={key}
                  type={key === "contact_email" ? "email" : "text"}
                  maxLength={
                    key === "company_name"
                      ? 200
                      : key === "registration_number"
                        ? 80
                        : key === "contact_email"
                          ? 254
                          : 160
                  }
                  autoComplete={
                    key === "contact_email" ? "email" : key === "contact_name" ? "name" : "off"
                  }
                  value={fields[key]}
                  onChange={(event) => setFields({ ...fields, [key]: event.target.value })}
                />
              )}
            </div>
          ))}
        </div>
        <div className="form-actions">
          <span>Saving does not submit the application for review.</span>
          <Button type="submit" disabled={busy}>
            {busy ? "Saving…" : "Save draft"}
          </Button>
        </div>
      </form>
    </>
  )
}

function EditPage() {
  const { id = "" } = useParams()
  const result = useQuery({ queryKey: ["application", id], queryFn: () => api.application(id) })
  if (result.isPending) return <Loading />
  if (result.error) return <ErrorPage error={result.error} />
  return <ApplicationForm key={`${id}-${result.data.version}`} initial={result.data} />
}
function DecisionList({ items }: { items: Decision[] }) {
  return (
    <div className="history-list">
      {items.length ? (
        items.map((item, index) => (
          <div className="history-item" key={`${item.action}-${index}`}>
            <strong>{item.action.replaceAll("_", " ")}</strong>
            <span>
              {item.actor_name} · {formatDate(item.created_at)}
            </span>
            {item.reason && <p>{item.reason}</p>}
          </div>
        ))
      ) : (
        <p className="muted">No decisions recorded yet.</p>
      )}
    </div>
  )
}

function ApplicationDetail() {
  const { id = "" } = useParams()
  const session = useSession()
  const queryClient = useQueryClient()
  const result = useQuery({ queryKey: ["application", id], queryFn: () => api.application(id) })
  const validation = useQuery({
    queryKey: ["validation", id],
    queryFn: () => api.validation(id),
    enabled: !!result.data,
  })
  const decisions = useQuery({
    queryKey: ["decisions", id],
    queryFn: () => api.decisions(id),
    enabled: !!result.data,
  })
  const [actionError, setActionError] = useState<unknown>(null)
  const action = useMutation({
    mutationFn: async (type: "submit" | "begin-review" | "approve") => {
      if (!result.data) throw new Error("Application not loaded")
      return api.transition(id, type, result.data.version)
    },
    onSuccess: async () => {
      setActionError(null)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["application", id] }),
        queryClient.invalidateQueries({ queryKey: ["applications"] }),
        queryClient.invalidateQueries({ queryKey: ["decisions", id] }),
        queryClient.invalidateQueries({ queryKey: ["validation", id] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] }),
        queryClient.invalidateQueries({ queryKey: ["notifications"] }),
        queryClient.invalidateQueries({ queryKey: ["activity", id] }),
      ])
    },
    onError: setActionError,
  })
  useEffect(() => {
    if (result.data) setTitle(result.data.company_name || "Application")
  }, [result.data])
  if (result.isPending) return <Loading />
  if (result.error) return <ErrorPage error={result.error} />
  const application = result.data
  const isClient = session.user.role === "client"
  const canEdit = isClient && ["draft", "changes_requested"].includes(application.status)
  return (
    <>
      <Link className="back-link" to={isClient ? "/applications" : "/review"}>
        <ArrowLeft size={16} /> Back to {isClient ? "applications" : "review queue"}
      </Link>
      <div className="page-heading">
        <div>
          <p className="eyebrow">APPLICATION · {application.id.slice(-6)}</p>
          <h1>{application.company_name || "Untitled draft"}</h1>
          <div className="title-meta">
            <StatusBadge status={application.status} />
            <span>Updated {formatDate(application.updated_at)}</span>
          </div>
        </div>
        {canEdit && (
          <Link className={buttonVariants({ variant: "outline" })} to={`/applications/${id}/edit`}>
            Edit application
          </Link>
        )}
      </div>
      <ErrorNotice error={actionError} />
      <div className="detail-grid">
        <section className="content-card detail-card">
          <div className="card-heading">
            <h2>Application details</h2>
            <span>Version {application.version}</span>
          </div>
          <dl className="detail-list">
            {fieldNames.map(({ key, label }) => (
              <div key={key}>
                <dt>{label}</dt>
                <dd>{application[key] || "Not provided"}</dd>
              </div>
            ))}
          </dl>
        </section>
        <div className="detail-side">
          <section className="content-card side-card">
            <h2>Review readiness</h2>
            {validation.isPending ? (
              <p className="muted">Checking requirements…</p>
            ) : validation.error ? (
              <ErrorNotice error={validation.error} />
            ) : (
              <>
                <p className="muted">
                  {validation.data.can_approve
                    ? "Required evidence is ready for review."
                    : "Complete these checks before approval:"}
                </p>
                <ul className="blocker-list">
                  {validation.data.approval_blockers.map((blocker) => (
                    <li key={blocker}>{blocker}</li>
                  ))}
                </ul>
              </>
            )}
            {application.demo_case && (
              <p className="demo-note">
                Seeded scenario: {application.demo_case.replaceAll("_", " ")}. The sample documents
                are fictional.
              </p>
            )}
          </section>
          <section className="content-card side-card">
            <h2>Actions</h2>
            {isClient && application.status === "draft" && (
              <>
                <p className="muted">Upload company details and an invoice before submitting.</p>
                <Button
                  disabled={action.isPending || !validation.data?.can_submit}
                  onClick={() => action.mutate("submit")}
                >
                  Submit application
                </Button>
              </>
            )}
            {isClient && application.status === "changes_requested" && (
              <>
                <p className="muted">Update the details or replace documents, then resubmit.</p>
                <Link
                  className={buttonVariants({ variant: "outline" })}
                  to={`/applications/${id}/edit`}
                >
                  Edit details
                </Link>
                <Button
                  disabled={action.isPending || !validation.data?.can_submit}
                  onClick={() => action.mutate("submit")}
                >
                  Resubmit application
                </Button>
              </>
            )}
            {!isClient && application.status === "submitted" && (
              <Button disabled={action.isPending} onClick={() => action.mutate("begin-review")}>
                Begin review
              </Button>
            )}
            {!isClient && application.status === "in_review" && (
              <>
                <p className="muted">
                  Use Proposed actions below to request changes with a separate confirmation.
                </p>
                <div className="approval-note">
                  <Button
                    disabled={action.isPending || !validation.data?.can_approve}
                    onClick={() => action.mutate("approve")}
                  >
                    Approve application
                  </Button>
                  {!validation.data?.can_approve && (
                    <p>Resolve the requirements above before approval.</p>
                  )}
                </div>
              </>
            )}
            {isClient && ["submitted", "in_review"].includes(application.status) && (
              <p className="muted">
                Waiting for the reviewer. You can inspect the submitted documents below.
              </p>
            )}
            {application.status === "approved" && (
              <p className="muted">This application is read-only.</p>
            )}
            {application.status === "changes_requested" && !isClient && (
              <p className="muted">Waiting for the client to provide corrections.</p>
            )}
            {application.status === "draft" && !isClient && (
              <p className="muted">Waiting for the client to submit.</p>
            )}
          </section>
          <section className="content-card side-card">
            <h2>Decisions</h2>
            {decisions.isPending ? (
              <p className="muted">Loading decisions…</p>
            ) : decisions.error ? (
              <ErrorNotice error={decisions.error} />
            ) : (
              <DecisionList items={decisions.data} />
            )}
          </section>
        </div>
      </div>
      <DocumentsPanel application={application} role={session.user.role} />
      {!isClient && <EvidencePanel applicationId={id} />}
      {!isClient && <ProposedActionsPanel application={application} />}
      <DiscussionPanel application={application} />
    </>
  )
}
function Forbidden({ message = "You do not have access to this page." }: { message?: string }) {
  useEffect(() => setTitle("Access denied"), [])
  return (
    <div className="state-panel">
      <h1>Access denied</h1>
      <p>{message}</p>
      <Link to="/">Go to your workspace</Link>
    </div>
  )
}
function ErrorPage({ error }: { error: unknown }) {
  return (
    <div className="state-panel">
      <h1>
        {error instanceof ApiError && error.status === 404
          ? "Application not found"
          : "Unable to load application"}
      </h1>
      <ErrorNotice error={error} />
      <Link to="/">Go to your workspace</Link>
    </div>
  )
}
function Home() {
  const session = useSession()
  return <Navigate to={session.user.role === "reviewer" ? "/review" : "/applications"} replace />
}
function NotFound() {
  return (
    <div className="state-panel">
      <h1>Page not found</h1>
      <Link to="/">Go to your workspace</Link>
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Protected />}>
        <Route index element={<Home />} />
        <Route path="/applications" element={<ApplicationList />} />
        <Route path="/review" element={<ApplicationList reviewer />} />
        <Route path="/applications/new" element={<ApplicationForm />} />
        <Route path="/applications/:id/edit" element={<EditPage />} />
        <Route path="/applications/:id" element={<ApplicationDetail />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/policies" element={<PolicyLibraryPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
