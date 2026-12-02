import { useEffect, useState } from "react";
import { analyzeNextFocus } from "../api.js";

export default function OverviewTab({ plan, onSelectTab, onError }) {
  const [loadingFocus, setLoadingFocus] = useState(false);
  const [focusResult, setFocusResult] = useState(null);

  useEffect(() => {
    setFocusResult(null);
  }, [plan.slug]);

  const analysis = plan.skill_analysis || {};
  const strengths = analysis.strengths || [];
  const gaps = analysis.gaps || [];
  const priorities = analysis.priorities || [];

  async function handleAnalyzeFocus() {
    setLoadingFocus(true);
    try {
      const res = await analyzeNextFocus(plan.slug);
      setFocusResult(res.result);
    } catch (err) {
      onError(err.message);
    } finally {
      setLoadingFocus(false);
    }
  }

  return (
    <div>
      <div className="grid-2">
        <article className="card">
          <div className="card-header">
            <h2>Readiness &amp; Next Focus</h2>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={loadingFocus}
              onClick={handleAnalyzeFocus}
            >
              {loadingFocus ? "Analyzing..." : "Analyze Next Steps"}
            </button>
          </div>
          <p className="body-muted">
            {analysis.readiness?.rationale ||
              "Review your strengths, gaps, and priorities below."}
          </p>

          {focusResult ? (
            <div className="focus-panel">
              <p className="focus-summary">{focusResult.summary}</p>
              <div className="focus-steps">
                {(focusResult.priority_next_steps || []).map((step, idx) => (
                  <div key={idx} className="focus-step">
                    <div>
                      <div className="focus-step-title">{step.title}</div>
                      <div className="focus-step-reason">{step.reason}</div>
                    </div>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onSelectTab(step.target_tab)}
                    >
                      Open
                    </button>
                  </div>
                ))}
              </div>
              {focusResult.suggested_project_focus && (
                <p className="focus-project-note">
                  {focusResult.suggested_project_focus}
                </p>
              )}
            </div>
          ) : (
            <div className="focus-placeholder">
              Check off completed topics or milestones as you study, then run{" "}
              <strong>Analyze Next Steps</strong> for tailored guidance based on
              your current progress.
            </div>
          )}
        </article>

        <article className="card">
          <div className="card-header">
            <h2>Priority Focus Areas</h2>
          </div>
          <ol className="priority-list">
            {priorities.map((item) => (
              <li key={item.id}>
                <strong>{item.title}</strong>
                {item.description && <span>{item.description}</span>}
              </li>
            ))}
          </ol>
        </article>
      </div>

      <div className="grid-2">
        <article className="card">
          <div className="card-header">
            <h2>Current Strengths</h2>
            <span className="count-pill">{strengths.length}</span>
          </div>
          <ul className="detail-list">
            {strengths.map((item) => (
              <li key={item.id}>
                <strong>{item.title}</strong>
                {item.description && <span>{item.description}</span>}
              </li>
            ))}
          </ul>
        </article>

        <article className="card">
          <div className="card-header">
            <h2>Critical Skill Gaps</h2>
            <span className="count-pill">{gaps.length}</span>
          </div>
          <ul className="detail-list">
            {gaps.map((item) => (
              <li key={item.id}>
                <strong>{item.title}</strong>
                {item.description && <span>{item.description}</span>}
              </li>
            ))}
          </ul>
        </article>
      </div>
    </div>
  );
}
