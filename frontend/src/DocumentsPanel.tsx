import { useEffect, useState, type FormEvent } from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import {
  api,
  ApiError,
  type Application,
  type DocumentVersion,
  type ValidationFlag,
} from "@/lib/api"

const documentTypes = ["company_details", "invoice"] as const
const labels = { company_details: "Company details", invoice: "Invoice" }
const fieldLabels: Record<string, string> = {
  company_name: "Company name",
  registration_number: "Registration number",
  invoice_number: "Invoice number",
  invoice_date: "Invoice date",
}

function ErrorText({ error }: { error: unknown }) {
  if (!error) return null
  return (
    <p className="document-error" role="alert">
      {error instanceof ApiError || error instanceof Error
        ? error.message
        : "The action failed. Please try again."}
    </p>
  )
}

export function DocumentsPanel({
  application,
  role,
}: {
  application: Application
  role: "client" | "reviewer"
}) {
  const queryClient = useQueryClient()
  const id = application.id
  const documents = useQuery({
    queryKey: ["documents", id],
    queryFn: () => api.documents(id),
    refetchInterval: (query) =>
      query.state.data?.some(
        (item) => item.is_current && ["queued", "processing"].includes(item.status),
      )
        ? 2000
        : false,
  })
  const flags = useQuery({
    queryKey: ["flags", id],
    queryFn: () => api.flags(id),
    refetchInterval: documents.data?.some(
      (item) => item.is_current && ["queued", "processing"].includes(item.status),
    )
      ? 2000
      : false,
  })
  const corrections = useQuery({
    queryKey: ["corrections", id],
    queryFn: () => api.corrections(id),
  })
  const [fileType, setFileType] = useState<(typeof documentTypes)[number]>("company_details")
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [resolutionReason, setResolutionReason] = useState("")
  const [correctionField, setCorrectionField] = useState("company_name")
  const [correctionValue, setCorrectionValue] = useState("")
  const [correctionReason, setCorrectionReason] = useState("")
  const [correctionDoc, setCorrectionDoc] = useState("")
  const canUpload = role === "client" && ["draft", "changes_requested"].includes(application.status)
  const canReview = role === "reviewer" && application.status === "in_review"

  async function refresh() {
    await Promise.all(
      ["application", "validation", "documents", "flags", "corrections"].map((key) =>
        queryClient.invalidateQueries({ queryKey: [key, id] }),
      ),
    )
  }
  async function run(operation: () => Promise<unknown>) {
    setBusy(true)
    setError(null)
    try {
      await operation()
      await refresh()
    } catch (cause) {
      setError(cause)
    } finally {
      setBusy(false)
    }
  }
  function submitUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (file)
      void run(async () => {
        await api.uploadDocument(id, fileType, application.version, file)
        setFile(null)
        const input = document.getElementById("document-file") as HTMLInputElement | null
        if (input) input.value = ""
      })
  }
  function resolve(flag: ValidationFlag, status: "resolved" | "dismissed") {
    void run(async () => {
      await api.resolveFlag(id, flag.id, application.version, status, resolutionReason)
      setResolutionReason("")
    })
  }
  const processingSignature = documents.data?.map((item) => `${item.id}:${item.status}`).join("|")
  useEffect(() => {
    if (processingSignature) void queryClient.invalidateQueries({ queryKey: ["validation", id] })
  }, [processingSignature, queryClient, id])
  const current = documents.data?.filter((document) => document.is_current) || []
  const prior = documents.data?.filter((document) => !document.is_current) || []
  const openFlags = flags.data?.filter((flag) => flag.active && flag.status === "open") || []

  return (
    <section className="content-card document-panel" aria-labelledby="document-heading">
      <div className="card-heading">
        <h2 id="document-heading">Documents and evidence</h2>
        <span>{current.length} of 2 types added</span>
      </div>
      <ErrorText error={error} />
      {canUpload && (
        <form noValidate className="document-upload" onSubmit={submitUpload}>
          <h3>Add or replace a document</h3>
          <p className="muted">
            PDF or UTF-8 text, up to 8 MB. New uploads keep previous versions available for review.
          </p>
          <div className="document-controls">
            <label>
              Document type
              <select
                value={fileType}
                onChange={(event) => setFileType(event.target.value as typeof fileType)}
              >
                {documentTypes.map((type) => (
                  <option key={type} value={type}>
                    {labels[type]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              File
              <input
                id="document-file"
                type="file"
                accept=".pdf,.txt,application/pdf,text/plain"
                onChange={(event) => setFile(event.target.files?.[0] || null)}
              />
            </label>
            <Button type="submit" disabled={busy || !file}>
              {busy ? "Uploading…" : "Upload document"}
            </Button>
          </div>
        </form>
      )}
      {documents.isPending ? (
        <p className="muted">Loading documents…</p>
      ) : documents.error ? (
        <ErrorText error={documents.error} />
      ) : (
        <>
          <div className="document-list">
            {documentTypes.map((type) => {
              const document = current.find((item) => item.document_type === type)
              return (
                <article className="document-item" key={type}>
                  <div className="document-title">
                    <h3>{labels[type]}</h3>
                    <span
                      className={`document-status document-status-${document?.status || "missing"}`}
                    >
                      {document?.status || "Missing"}
                    </span>
                  </div>
                  {!document ? (
                    <p className="muted">No document uploaded.</p>
                  ) : (
                    <>
                      <div className="document-meta">
                        <strong>{document.original_filename}</strong>
                        <span>
                          Version {document.version} · {(document.size_bytes / 1024).toFixed(1)} KB
                        </span>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() =>
                            void run(() =>
                              api.downloadDocument(document.id, document.original_filename),
                            )
                          }
                        >
                          Download
                        </Button>
                      </div>
                      {document.status === "failed" && (
                        <div className="document-failure" role="status">
                          <p>{document.error_message || "Processing failed."}</p>
                          {role === "reviewer" && (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={busy}
                              onClick={() => void run(() => api.retryDocument(document.id))}
                            >
                              Retry processing
                            </Button>
                          )}
                        </div>
                      )}
                      {["queued", "processing"].includes(document.status) && (
                        <p className="muted" role="status">
                          Processing evidence. This usually takes a few seconds.
                        </p>
                      )}
                      {document.status === "completed" && <Evidence document={document} />}
                    </>
                  )}
                </article>
              )
            })}
          </div>
          {prior.length > 0 && (
            <details className="prior-versions">
              <summary>Previous document versions ({prior.length})</summary>
              {prior.map((document) => (
                <div key={document.id} className="prior-version">
                  <span>
                    {labels[document.document_type]} v{document.version} ·{" "}
                    {document.original_filename} · {document.status}
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      void run(() => api.downloadDocument(document.id, document.original_filename))
                    }
                  >
                    Download
                  </Button>
                  <Evidence document={document} />
                </div>
              ))}
            </details>
          )}
        </>
      )}
      <div className="review-evidence">
        <h3>Discrepancy checks</h3>
        {flags.isPending ? (
          <p className="muted">Checking documents…</p>
        ) : flags.error ? (
          <ErrorText error={flags.error} />
        ) : openFlags.length ? (
          <>
            <p className="muted">
              Open findings block approval until a reviewer records a resolution.
            </p>
            {openFlags.map((flag) => (
              <div className="flag-item" key={flag.id}>
                <strong>{flag.message}</strong>
                <small>{flag.code.replaceAll("_", " ")}</small>
                {canReview && (
                  <div className="flag-actions">
                    <label>
                      Resolution reason
                      <textarea
                        className="resize-none"
                        rows={2}
                        value={resolutionReason}
                        onChange={(event) => setResolutionReason(event.target.value)}
                        placeholder="Record how this was checked"
                      />
                    </label>
                    <div>
                      <Button
                        size="sm"
                        disabled={busy || !resolutionReason.trim()}
                        onClick={() => resolve(flag, "resolved")}
                      >
                        Mark resolved
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={busy || !resolutionReason.trim()}
                        onClick={() => resolve(flag, "dismissed")}
                      >
                        Dismiss with reason
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </>
        ) : (
          <p className="muted">No open discrepancies in the current evidence.</p>
        )}
        {flags.data?.some((flag) => !flag.active || flag.status !== "open") && (
          <details className="prior-versions">
            <summary>Finding history</summary>
            {flags.data
              .filter((flag) => !flag.active || flag.status !== "open")
              .map((flag) => (
                <p key={flag.id}>
                  {flag.message} · {flag.active ? flag.status : "superseded"}
                  {flag.resolution_reason ? ` · ${flag.resolution_reason}` : ""}
                </p>
              ))}
          </details>
        )}
      </div>
      {role === "reviewer" && (
        <div className="review-evidence">
          <h3>Reviewer corrections</h3>
          <p className="muted">
            Corrections are recorded separately from the original file and extracted values.
          </p>
          {canReview && current.length > 0 && (
            <form
              noValidate
              className="correction-form"
              onSubmit={(event) => {
                event.preventDefault()
                void run(async () => {
                  await api.addCorrection(
                    id,
                    application.version,
                    correctionDoc || current[0].id,
                    correctionField,
                    correctionValue,
                    correctionReason,
                  )
                  setCorrectionValue("")
                  setCorrectionReason("")
                })
              }}
            >
              <label>
                Source document
                <select
                  value={correctionDoc || current[0].id}
                  onChange={(event) => setCorrectionDoc(event.target.value)}
                >
                  {current.map((document) => (
                    <option value={document.id} key={document.id}>
                      {labels[document.document_type]} v{document.version}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Field
                <select
                  value={correctionField}
                  onChange={(event) => setCorrectionField(event.target.value)}
                >
                  {Object.entries(fieldLabels).map(([key, label]) => (
                    <option value={key} key={key}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Corrected value
                <input
                  value={correctionValue}
                  onChange={(event) => setCorrectionValue(event.target.value)}
                  maxLength={500}
                />
              </label>
              <label>
                Reason
                <textarea
                  className="resize-none"
                  rows={2}
                  value={correctionReason}
                  onChange={(event) => setCorrectionReason(event.target.value)}
                />
              </label>
              <Button
                type="submit"
                disabled={busy || !correctionValue.trim() || !correctionReason.trim()}
              >
                Record correction
              </Button>
            </form>
          )}
          {corrections.data?.length ? (
            <div className="correction-history">
              {corrections.data.map((item) => (
                <p key={item.id}>
                  <strong>
                    {fieldLabels[item.field_name] || item.field_name}: {item.corrected_value}
                  </strong>
                  <br />
                  {item.reason}
                </p>
              ))}
            </div>
          ) : (
            <p className="muted">No corrections recorded.</p>
          )}
        </div>
      )}
    </section>
  )
}

function Evidence({ document }: { document: DocumentVersion }) {
  if (!document.fields.length)
    return (
      <p className="muted">
        No labelled fields found. The file remains available for manual review.
      </p>
    )
  return (
    <dl className="extracted-fields">
      {document.fields.map((field) => (
        <div key={field.field_name}>
          <dt>{fieldLabels[field.field_name] || field.field_name}</dt>
          <dd>
            <strong>{field.value}</strong>
            <small>
              Source{field.page_number ? ` · page ${field.page_number}` : ""}:{" "}
              {field.source_excerpt}
            </small>
          </dd>
        </div>
      ))}
    </dl>
  )
}
