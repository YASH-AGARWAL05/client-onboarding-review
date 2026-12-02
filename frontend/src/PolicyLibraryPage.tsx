import { useEffect } from "react"
import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"

function PolicyText({ content }: { content: string }) {
  return (
    <div className="policy-text">
      {content
        .split("\n")
        .filter((line) => line.trim())
        .map((line, index) =>
          line.startsWith("## ") ? <h3 key={index}>{line.slice(3)}</h3> : <p key={index}>{line}</p>,
        )}
    </div>
  )
}

export function PolicyLibraryPage() {
  const library = useQuery({ queryKey: ["policy-library"], queryFn: api.policyLibrary })
  useEffect(() => {
    document.title = "Policy library · Intake"
  }, [])
  const indexed = library.data?.filter((item) => item.index_status === "indexed").length ?? 0
  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">FICTIONAL INTERNAL GUIDANCE</p>
          <h1>Policy library</h1>
          <p className="muted">
            Current policy versions and their indexing state. These are demo rules, not legal
            requirements.
          </p>
        </div>
      </div>
      <section className="content-card policy-page">
        <div className="card-heading">
          <h2>Current policies</h2>
          <span>
            {library.data ? `${indexed} of ${library.data.length} indexed` : "Checking index…"}
          </span>
        </div>
        {library.isPending ? (
          <p role="status">Loading policies…</p>
        ) : library.error ? (
          <div className="document-error" role="alert">
            Could not load policies.{" "}
            <Button size="sm" variant="outline" onClick={() => void library.refetch()}>
              Try again
            </Button>
          </div>
        ) : library.data?.length ? (
          <div className="policy-list">
            {library.data.map((item) => (
              <details key={item.slug} className="policy-item">
                <summary>
                  <strong>{item.title}</strong>
                  <span>
                    Version {item.version} · {item.passage_count} indexed passages ·{" "}
                    {item.vector_count} vectors
                  </span>
                  <em className={item.index_status === "indexed" ? "index-ready" : "index-pending"}>
                    {item.index_status === "indexed" ? "Indexed" : "Not indexed"}
                  </em>
                </summary>
                <div className="policy-content">
                  <p className="muted">Current version · {item.slug}</p>
                  <PolicyText content={item.content} />
                </div>
              </details>
            ))}
          </div>
        ) : (
          <p className="muted">
            No current policies. Run the explicit demo policy seed to add them.
          </p>
        )}
      </section>
    </>
  )
}
