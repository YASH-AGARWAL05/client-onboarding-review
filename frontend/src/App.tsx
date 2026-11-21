import { FileText, Layers3, ShieldCheck } from "lucide-react"

const stages = [
  { number: "01", name: "Project foundation", state: "Current phase" },
  { number: "02", name: "Client onboarding", state: "Planned" },
  { number: "03", name: "Document review", state: "Planned" },
  { number: "04", name: "Cited answers", state: "Planned" },
  { number: "05", name: "Approved actions", state: "Planned" },
  { number: "06", name: "Complete experience", state: "Planned" },
  { number: "07", name: "Verification", state: "Planned" },
]

export default function App() {
  return (
    <div className="app-frame">
      <header className="topbar">
        <div className="brand-mark" aria-hidden="true"><Layers3 size={19} strokeWidth={2.1} /></div>
        <div className="brand-name">Intake</div>
        <span className="topbar-caption">Client onboarding and review</span>
        <span className="topbar-phase">FOUNDATION</span>
      </header>
      <main className="main-layout">
        <section className="intro" aria-labelledby="page-title">
          <div className="eyebrow">PROJECT SETUP <span className="eyebrow-line" /></div>
          <h1 id="page-title">A clearer path from submission to decision.</h1>
          <p className="intro-copy">Intake will give clients a place to submit company details and documents, and reviewers a workspace to check evidence, resolve discrepancies, and record decisions.</p>
          <div className="phase-note"><span className="phase-dot" /> Phase 1 establishes the application foundation. Onboarding and review features are planned for later phases.</div>
        </section>
        <section className="content-grid" aria-label="Foundation overview">
          <div className="panel roadmap">
            <div className="panel-heading"><div><p className="section-kicker">BUILD PLAN</p><h2>Seven phases</h2></div><span className="count">01 / 07</span></div>
            <ol className="stage-list">{stages.map((stage) => <li className={stage.number === "01" ? "stage active" : "stage"} key={stage.number}><span className="stage-number">{stage.number}</span><span className="stage-name">{stage.name}</span><span className="stage-state">{stage.state}</span></li>)}</ol>
          </div>
          <div className="side-column">
            <div className="panel scope-panel"><p className="section-kicker">CURRENT SCOPE</p><h2>Foundation, ready for the workflow.</h2><p>The frontend, API, database configuration, and migration baseline are the only implemented parts in this phase.</p><div className="scope-rule" /><div className="scope-row"><FileText size={18} aria-hidden="true" /><span>Workflow screens and sample documents come next.</span></div><div className="scope-row"><ShieldCheck size={18} aria-hidden="true" /><span>Provider credentials are not needed to run this phase.</span></div></div>
            <div className="footnote">Fictional consultancy demo · No client records are shown in this phase</div>
          </div>
        </section>
      </main>
    </div>
  )
}
