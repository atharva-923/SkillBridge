export default function RoadmapTab({ plan, onToggleProgress }) {
  const phases = plan.roadmap?.phases || [];
  const doneTopics = new Set(plan.progress?.completed_topics || []);
  const doneMilestones = new Set(plan.progress?.completed_milestones || []);

  if (phases.length === 0) {
    return (
      <div className="card">
        No learning roadmap phases were found in this plan.
      </div>
    );
  }

  return (
    <div className="stack">
      {phases.map((phase) => (
        <article key={phase.id} className="card">
          <div className="phase-card-head">
            <h2>{phase.title}</h2>
            {phase.duration && (
              <span className="count-pill">{phase.duration}</span>
            )}
          </div>

          <div className="phase-grid">
            <div>
              <h3 className="sub-heading">Core Topics</h3>
              <ul className="check-list">
                {(phase.topics || []).map((topic) => {
                  const checked = doneTopics.has(topic.id);
                  return (
                    <li key={topic.id}>
                      <label className={`check-item${checked ? " done" : ""}`}>
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() =>
                            onToggleProgress("completed_topics", topic.id)
                          }
                        />
                        <span>{topic.text}</span>
                      </label>
                    </li>
                  );
                })}
              </ul>
            </div>

            <div>
              {phase.resources?.length > 0 && (
                <>
                  <h3 className="sub-heading">Recommended Resources</h3>
                  <ul className="resource-list">
                    {phase.resources.map((res, idx) => (
                      <li key={idx}>
                        {res.url ? (
                          <a
                            href={res.url}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            {res.label || res.url}
                          </a>
                        ) : (
                          res.label
                        )}
                      </li>
                    ))}
                  </ul>
                </>
              )}

              {phase.milestones?.length > 0 && (
                <>
                  <h3 className="sub-heading">Measurable Milestones</h3>
                  <ul className="check-list">
                    {phase.milestones.map((ms) => {
                      const checked = doneMilestones.has(ms.id);
                      return (
                        <li key={ms.id}>
                          <label
                            className={`check-item${checked ? " done" : ""}`}
                          >
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() =>
                                onToggleProgress("completed_milestones", ms.id)
                              }
                            />
                            <span>{ms.text}</span>
                          </label>
                        </li>
                      );
                    })}
                  </ul>
                </>
              )}
            </div>
          </div>
        </article>
      ))}
    </div>
  );
}
