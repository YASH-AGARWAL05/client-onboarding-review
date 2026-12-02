import { useState } from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { api, type Application } from "@/lib/api"

export function ProposedActionsPanel({ application }: { application: Application }) {
  const client = useQueryClient()
  const proposals = useQuery({
    queryKey: ["proposals", application.id],
    queryFn: () => api.proposals(application.id),
  })
  const tasks = useQuery({
    queryKey: ["review-tasks", application.id],
    queryFn: () => api.reviewTasks(application.id),
  })
  const capabilities = useQuery({
    queryKey: ["evidence-capabilities"],
    queryFn: api.evidenceCapabilities,
  })
  const [reason, setReason] = useState("")
  const [title, setTitle] = useState("")
  const [description, setDescription] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  async function run(operation: () => Promise<unknown>) {
    setBusy(true)
    setError("")
    try {
      await operation()
      await Promise.all([
        client.invalidateQueries({ queryKey: ["proposals", application.id] }),
        client.invalidateQueries({ queryKey: ["review-tasks", application.id] }),
        client.invalidateQueries({ queryKey: ["application", application.id] }),
        client.invalidateQueries({ queryKey: ["validation", application.id] }),
        client.invalidateQueries({ queryKey: ["decisions", application.id] }),
        client.invalidateQueries({ queryKey: ["applications"] }),
        client.invalidateQueries({ queryKey: ["activity", application.id] }),
        client.invalidateQueries({ queryKey: ["dashboard-summary"] }),
        client.invalidateQueries({ queryKey: ["notifications"] }),
      ])
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Action could not be completed")
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="content-card proposal-panel" aria-labelledby="proposal-heading">
      <div className="card-heading">
        <div>
          <p className="eyebrow">REVIEWER APPROVAL</p>
          <h2 id="proposal-heading">Proposed actions</h2>
        </div>
        <span>Confirm before applying</span>
      </div>
      <p className="muted">
        For {application.company_name}. Review the exact wording below, then confirm or reject it.
        Proposals expire after 10 minutes or when the application changes.
      </p>
      {application.status === "in_review" && (
        <div className="proposal-form">
          {capabilities.data?.generation_available && (
            <Button
              variant="outline"
              disabled={busy}
              onClick={() => void run(() => api.suggestChanges(application.id))}
            >
              Suggest from evidence
            </Button>
          )}
          <label htmlFor="proposal-reason">Reason to request changes</label>
          <textarea
            id="proposal-reason"
            rows={3}
            maxLength={1000}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder="State what the client needs to correct"
          />
          <Button
            variant="outline"
            disabled={busy || !reason.trim()}
            onClick={() =>
              void run(async () => {
                await api.proposeChanges(application.id, application.version, reason)
                setReason("")
              })
            }
          >
            Propose request
          </Button>
        </div>
      )}
      {application.status !== "approved" && (
        <div className="proposal-form">
          <label htmlFor="task-title">Review task</label>
          <input
            id="task-title"
            maxLength={160}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="Task title"
          />
          <textarea
            aria-label="Task description"
            rows={2}
            maxLength={2000}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="Describe the follow-up"
          />
          <Button
            variant="outline"
            disabled={busy || !title.trim() || !description.trim()}
            onClick={() =>
              void run(async () => {
                await api.proposeTask(application.id, application.version, title, description)
                setTitle("")
                setDescription("")
              })
            }
          >
            Propose task
          </Button>
        </div>
      )}
      {error && (
        <p className="document-error" role="alert">
          {error}
        </p>
      )}
      <div className="proposal-list">
        <h3>Approval history</h3>
        {proposals.isPending ? (
          <p className="muted">Loading proposals…</p>
        ) : proposals.error ? (
          <p className="document-error">Could not load proposals.</p>
        ) : proposals.data?.length ? (
          proposals.data.map((item) => (
            <article className="proposal-item" key={item.id}>
              <strong>
                {item.kind === "request_changes" ? "Request changes" : "Create review task"}
              </strong>
              <span>
                {item.status.replaceAll("_", " ")} · application version {item.expected_version}
              </span>
              <p>
                {item.kind === "request_changes"
                  ? item.arguments.reason
                  : `${item.arguments.title}: ${item.arguments.description}`}
              </p>
              {item.status === "pending" && (
                <div>
                  <Button
                    size="sm"
                    disabled={busy || application.version !== item.expected_version}
                    onClick={() => void run(() => api.confirmProposal(item.id))}
                  >
                    Approve proposed action
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={busy}
                    onClick={() => void run(() => api.rejectProposal(item.id))}
                  >
                    Reject
                  </Button>
                </div>
              )}
              {item.status === "executed" && (
                <small>Applied and recorded in activity history.</small>
              )}
            </article>
          ))
        ) : (
          <p className="muted">No proposed actions yet.</p>
        )}
      </div>
      {tasks.data && tasks.data.length > 0 && (
        <div className="proposal-list">
          <h3>Review tasks</h3>
          {tasks.data.map((task) => (
            <article className="proposal-item" key={task.id}>
              <strong>{task.title}</strong>
              <span>{task.status}</span>
              <p>{task.description}</p>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
