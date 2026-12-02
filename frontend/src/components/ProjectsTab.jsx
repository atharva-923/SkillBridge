import { useState } from "react";

export default function ProjectsTab({ plan, onError }) {
  const projects = plan.projects?.projects || [];
  const [copiedKey, setCopiedKey] = useState(null);

  if (projects.length === 0) {
    return (
      <div className="card">No portfolio projects were found in this plan.</div>
    );
  }

  async function handleCopy(key, text) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1400);
    } catch {
      onError("Copy failed. You can select and copy the text directly.");
    }
  }

  return (
    <div className="stack">
      {projects.map((proj) => (
        <article key={proj.id} className="card">
          <div className="card-header">
            <h2>
              Project {proj.number}: {proj.title}
            </h2>
          </div>

          {proj.problem_statement && (
            <p className="project-problem">{proj.problem_statement}</p>
          )}

          <div className="project-columns">
            <div>
              <h3 className="sub-heading">Technology Stack</h3>
              <ul className="detail-list">
                {(proj.tech_stack || []).map((line, idx) => (
                  <li key={idx}>{line}</li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="sub-heading">Implementation Blueprint</h3>
              <ol className="step-list">
                {(proj.steps || []).map((step, idx) => (
                  <li key={idx}>{step}</li>
                ))}
              </ol>
            </div>
          </div>

          {proj.resume_bullets?.length > 0 && (
            <div className="bullet-box">
              <h3 className="sub-heading">Resume Impact Statements</h3>
              {proj.resume_bullets.map((bullet, idx) => {
                const key = `${proj.id}_${idx}`;
                return (
                  <div key={key} className="bullet-row">
                    <span>{bullet}</span>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => handleCopy(key, bullet)}
                    >
                      {copiedKey === key ? "Copied" : "Copy"}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </article>
      ))}
    </div>
  );
}
