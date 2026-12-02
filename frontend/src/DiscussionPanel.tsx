import { useState } from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { api, type Application } from "@/lib/api"

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(value),
  )
}

function eventLabel(value: string) {
  const labels: Record<string, string> = {
    "application.created": "Application created",
    "application.seeded": "Fictional application added",
    "application.updated": "Application updated",
    "application.submit": "Application submitted",
    "application.resubmit": "Application resubmitted",
    "application.begin_review": "Review started",
    "application.request_changes": "Changes requested",
    "application.approve": "Application approved",
    "document.uploaded": "Document uploaded",
    "document.seeded": "Fictional document added",
    "document.completed": "Document processed",
    "document.failed": "Document processing failed",
    "comment.posted": "Comment posted",
    "flag.resolved": "Finding reviewed",
    "reviewer.correction": "Field correction recorded",
    "action.proposed": "Action proposed",
    "action.approved": "Action confirmed",
    "action.rejected": "Action rejected",
    "mcp.request_changes": "Correction request applied",
    "mcp.create_review_task": "Review task created",
  }
  return labels[value] || value.replaceAll(".", " ").replaceAll("_", " ")
}

export function DiscussionPanel({ application }: { application: Application }) {
  const client = useQueryClient()
  const comments = useQuery({
    queryKey: ["comments", application.id],
    queryFn: () => api.comments(application.id),
  })
  const activity = useQuery({
    queryKey: ["activity", application.id],
    queryFn: () => api.activity(application.id),
  })
  const [body, setBody] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [success, setSuccess] = useState("")

  async function post() {
    if (!body.trim()) return
    setBusy(true)
    setError("")
    setSuccess("")
    try {
      await api.addComment(application.id, body.trim())
      setBody("")
      setSuccess("Comment added.")
      await Promise.all([
        client.invalidateQueries({ queryKey: ["comments", application.id] }),
        client.invalidateQueries({ queryKey: ["activity", application.id] }),
        client.invalidateQueries({ queryKey: ["dashboard-summary"] }),
      ])
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Comment could not be added.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="discussion-grid">
      <section className="content-card discussion-card" aria-labelledby="comments-heading">
        <div className="card-heading">
          <h2 id="comments-heading">Comments</h2>
          <span>{comments.data?.length ?? ""}</span>
        </div>
        <p className="muted">
          Messages are visible to the client and reviewers for this application.
        </p>
        {comments.isPending ? (
          <p role="status">Loading comments…</p>
        ) : comments.error ? (
          <div className="document-error" role="alert">
            Could not load comments.{" "}
            <Button size="sm" variant="outline" onClick={() => void comments.refetch()}>
              Try again
            </Button>
          </div>
        ) : comments.data?.length ? (
          <div className="comment-list">
            {comments.data.map((comment) => (
              <article className="comment-item" key={comment.id}>
                <div>
                  <strong>{comment.actor_name}</strong>
                  <span>
                    {comment.actor_role} · {formatDate(comment.created_at)}
                  </span>
                </div>
                <p>{comment.body}</p>
              </article>
            ))}
          </div>
        ) : (
          <p className="muted">No comments yet.</p>
        )}
        {application.status !== "approved" && (
          <div className="comment-form">
            <label htmlFor="new-comment">Add a comment</label>
            <textarea
              id="new-comment"
              rows={3}
              maxLength={2000}
              value={body}
              onChange={(event) => setBody(event.target.value)}
              placeholder="Share a question or update"
            />
            <Button disabled={busy || !body.trim()} onClick={() => void post()}>
              {busy ? "Posting…" : "Post comment"}
            </Button>
            {error && (
              <p className="document-error" role="alert">
                {error}
              </p>
            )}
            {success && (
              <p className="comment-success" role="status">
                {success}
              </p>
            )}
          </div>
        )}
      </section>
      <section className="content-card discussion-card" aria-labelledby="activity-heading">
        <div className="card-heading">
          <h2 id="activity-heading">Activity history</h2>
          <span>{activity.data?.length ?? ""} events</span>
        </div>
        {activity.isPending ? (
          <p role="status">Loading activity…</p>
        ) : activity.error ? (
          <div className="document-error" role="alert">
            Could not load activity.{" "}
            <Button size="sm" variant="outline" onClick={() => void activity.refetch()}>
              Try again
            </Button>
          </div>
        ) : activity.data?.length ? (
          <ol className="activity-list">
            {activity.data.map((event) => (
              <li key={event.id}>
                <strong>{eventLabel(event.event_type)}</strong>
                <span>
                  {event.actor_name} · {formatDate(event.created_at)}
                </span>
                {event.detail &&
                  !event.event_type.startsWith("action.") &&
                  !event.event_type.startsWith("mcp.") && (
                    <p>
                      {event.event_type.startsWith("document.") ||
                      event.event_type === "flag.resolved"
                        ? event.detail.replaceAll("_", " ")
                        : event.detail}
                    </p>
                  )}
              </li>
            ))}
          </ol>
        ) : (
          <p className="muted">No activity recorded yet.</p>
        )}
      </section>
    </div>
  )
}
