import { useEffect, useState } from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "react-router"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(value),
  )
}

export function NotificationsPage() {
  const client = useQueryClient()
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [busy, setBusy] = useState("")
  const [error, setError] = useState("")
  const notices = useQuery({
    queryKey: ["notifications", unreadOnly],
    queryFn: () => api.notifications(unreadOnly),
  })
  useEffect(() => {
    document.title = "Notifications · Intake"
  }, [])
  async function update(id?: string) {
    setBusy(id || "all")
    setError("")
    try {
      if (id) await api.markNotificationRead(id)
      else await api.markAllNotificationsRead()
      await Promise.all([
        client.invalidateQueries({ queryKey: ["notifications"] }),
        client.invalidateQueries({ queryKey: ["dashboard-summary"] }),
      ])
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update notifications.")
    } finally {
      setBusy("")
    }
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">WORKSPACE UPDATES</p>
          <h1>Notifications</h1>
          <p className="muted">Updates about applications you can access.</p>
        </div>
      </div>
      <section className="content-card notification-page">
        <div className="card-heading">
          <h2>Recent updates</h2>
          <div className="notification-controls">
            <label>
              <input
                type="checkbox"
                checked={unreadOnly}
                onChange={(event) => setUnreadOnly(event.target.checked)}
              />{" "}
              Unread only
            </label>
            <Button
              size="sm"
              variant="outline"
              disabled={!!busy || !notices.data?.some((item) => !item.read_at)}
              onClick={() => void update()}
            >
              Mark all read
            </Button>
          </div>
        </div>
        {error && (
          <p className="document-error" role="alert">
            {error}
          </p>
        )}
        {notices.isPending ? (
          <p role="status">Loading notifications…</p>
        ) : notices.error ? (
          <div className="document-error" role="alert">
            Could not load notifications.{" "}
            <Button size="sm" variant="outline" onClick={() => void notices.refetch()}>
              Try again
            </Button>
          </div>
        ) : notices.data?.length ? (
          <ul className="notification-list">
            {notices.data.map((item) => (
              <li key={item.id} className={!item.read_at ? "unread" : ""}>
                <div>
                  <strong>{item.title}</strong>
                  <span>{formatDate(item.created_at)}</span>
                </div>
                <p>{item.body}</p>
                <div className="notification-actions">
                  <Link to={`/applications/${item.application_id}`}>View application</Link>
                  {!item.read_at && (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={!!busy}
                      onClick={() => void update(item.id)}
                    >
                      {busy === item.id ? "Saving…" : "Mark read"}
                    </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">
            {unreadOnly ? "No unread notifications." : "No notifications yet."}
          </p>
        )}
      </section>
    </>
  )
}
