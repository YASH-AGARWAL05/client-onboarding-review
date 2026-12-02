import { useState, type FormEvent } from "react"
import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import {
  api,
  ApiError,
  type CitedAnswer,
  type EvidenceSearch,
  type EvidenceSource,
} from "@/lib/api"

function sourceLabel(source: EvidenceSource) {
  const type =
    source.source_kind === "policy"
      ? "Policy"
      : source.source_kind === "document"
        ? "Document"
        : "Application"
  return `${type} · ${source.title} · v${source.version}${source.page_number ? ` · page ${source.page_number}` : ""}`
}

export function EvidencePanel({ applicationId }: { applicationId: string }) {
  const capabilities = useQuery({
    queryKey: ["evidence-capabilities"],
    queryFn: api.evidenceCapabilities,
  })
  const policies = useQuery({ queryKey: ["policies"], queryFn: api.policies })
  const [question, setQuestion] = useState("")
  const [scope, setScope] = useState<"all" | "policy" | "documents">("all")
  const [search, setSearch] = useState<EvidenceSearch | null>(null)
  const [answer, setAnswer] = useState<CitedAnswer | null>(null)
  const [busy, setBusy] = useState<"search" | "answer" | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [source, setSource] = useState<EvidenceSource | null>(null)
  const [sourceBusy, setSourceBusy] = useState(false)
  const sources = answer?.sources || search?.sources || []

  async function run(kind: "search" | "answer") {
    if (!question.trim()) {
      setError("Enter a question or search terms.")
      return
    }
    setBusy(kind)
    setError(null)
    setSource(null)
    setSearch(null)
    setAnswer(null)
    try {
      if (kind === "search")
        setSearch(await api.searchEvidence(question.trim(), applicationId, scope))
      else setAnswer(await api.askQuestion(applicationId, question.trim()))
    } catch (cause) {
      setError(
        cause instanceof ApiError || cause instanceof Error
          ? cause.message
          : "Evidence could not be loaded.",
      )
    } finally {
      setBusy(null)
    }
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void run("search")
  }
  async function viewSource(sourceId: string) {
    setSourceBusy(true)
    setError(null)
    try {
      setSource(await api.evidenceSource(sourceId))
    } catch (cause) {
      setError(
        cause instanceof ApiError || cause instanceof Error
          ? cause.message
          : "Source could not be loaded.",
      )
    } finally {
      setSourceBusy(false)
    }
  }

  return (
    <section className="content-card evidence-panel" aria-labelledby="evidence-heading">
      <div className="card-heading">
        <div>
          <p className="eyebrow">READ-ONLY RESEARCH</p>
          <h2 id="evidence-heading">Review evidence</h2>
        </div>
        <span>
          {policies.data ? `${policies.data.length} fictional policies` : "Policy collection"}
        </span>
      </div>
      <p className="muted">
        Search current application documents and internal policies. Source passages include document
        versions and page numbers where available.
      </p>
      {capabilities.data && (
        <p className="evidence-capability" role="status">
          {capabilities.data.message}
        </p>
      )}
      {capabilities.error && (
        <p className="document-error" role="alert">
          Unable to check model availability. Keyword search is still available.
        </p>
      )}
      <form noValidate className="evidence-form" onSubmit={submit}>
        <label htmlFor="evidence-question">Question or search terms</label>
        <textarea
          className="resize-none"
          id="evidence-question"
          rows={3}
          maxLength={500}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Is this application ready for approval?"
        />
        <div className="evidence-controls">
          <label htmlFor="evidence-scope">
            Search scope
            <select
              id="evidence-scope"
              value={scope}
              onChange={(event) => setScope(event.target.value as typeof scope)}
            >
              <option value="all">Policies and current documents</option>
              <option value="policy">Policies only</option>
              <option value="documents">Current documents only</option>
            </select>
          </label>
          <Button type="submit" variant="outline" disabled={!!busy}>
            {busy === "search" ? "Searching…" : "Search sources"}
          </Button>
          <Button type="button" disabled={!!busy} onClick={() => void run("answer")}>
            {busy === "answer" ? "Checking…" : "Ask question"}
          </Button>
        </div>
      </form>
      {error && (
        <p className="document-error" role="alert">
          {error}
        </p>
      )}
      {answer && (
        <div className="answer-result" role="status">
          <div className="answer-status">
            <strong>
              {answer.status === "generated"
                ? "Cited answer"
                : answer.status === "missing_evidence"
                  ? "Evidence missing"
                  : "Answer unavailable"}
            </strong>
            <small>{answer.model ? `Model: ${answer.model}` : "No model response"}</small>
          </div>
          <p>{answer.message}</p>
          {answer.status === "generated" && (
            <p className="muted">
              Source IDs and quotes are checked automatically. Compare each claim with its source;
              this check cannot confirm that the passage supports the claim.
            </p>
          )}
          {answer.tools_used && (
            <details className="tool-activity">
              <summary>Evidence tools used ({answer.tools_used.length})</summary>
              <ul>
                {answer.tools_used.map((tool) => (
                  <li key={tool}>{tool.replaceAll("_", " ")}</li>
                ))}
              </ul>
            </details>
          )}
          {answer.claims.map((claim, index) => (
            <div className="answer-claim" key={index}>
              <span>{claim.kind}</span>
              <p>{claim.text}</p>
              <div>
                {claim.source_ids.map((id) => (
                  <div key={id}>
                    <button
                      className="citation-link"
                      type="button"
                      onClick={() => void viewSource(id)}
                    >
                      {id}
                    </button>
                    <small className="citation-quote">“{claim.source_quotes[id]}”</small>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
      {(search || answer) && (
        <div className="source-results">
          <div className="card-heading">
            <h3>Source passages</h3>
            <span>
              {sources.length} results · {answer?.retrieval_mode || search?.retrieval_mode} search
            </span>
          </div>
          {search?.semantic_note && <p className="muted">{search.semantic_note}</p>}
          {sources.length === 0 ? (
            <p className="muted">
              No matching source was found. Try different terms or inspect the documents directly.
            </p>
          ) : (
            sources.map((item) => (
              <article className="source-card" key={item.source_id}>
                <div>
                  <strong>{sourceLabel(item)}</strong>
                  <small>{item.heading}</small>
                </div>
                <p>{item.excerpt}</p>
                <Button variant="outline" size="sm" onClick={() => void viewSource(item.source_id)}>
                  View source
                </Button>
              </article>
            ))
          )}
        </div>
      )}
      {sourceBusy && (
        <p className="muted" role="status">
          Loading source…
        </p>
      )}
      {source && (
        <aside className="source-viewer" aria-label="Source viewer">
          <div className="card-heading">
            <h3>{sourceLabel(source)}</h3>
            <Button variant="outline" size="sm" onClick={() => setSource(null)}>
              Close source
            </Button>
          </div>
          <p className="source-id">{source.source_id}</p>
          <pre>{source.content || source.excerpt}</pre>
          {source.document_id && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => void api.downloadDocument(source.document_id!, source.title)}
            >
              Download original
            </Button>
          )}
        </aside>
      )}
      {policies.data && (
        <details className="prior-versions">
          <summary>Browse policy topics</summary>
          <ul>
            {policies.data.map((policy) => (
              <li key={policy.slug}>
                {policy.title} · v{policy.version}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  )
}
