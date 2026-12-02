export default function ProfileBanner({ plan, progressStats }) {
  const profile = plan.profile || {};
  const readiness = plan.skill_analysis?.readiness || {};
  const level = readiness.level || "Assessing";
  const isGood = /ready|intermediate|transition/i.test(level);

  return (
    <section className="profile-banner card">
      <div>
        <div className="profile-meta-row">
          <span className={`badge ${isGood ? "badge-good" : "badge-warn"}`}>
            Readiness: {level}
          </span>
          {profile.generated_on && (
            <span className="meta-date">Updated {profile.generated_on}</span>
          )}
        </div>
        <h1 className="profile-role">
          {profile.target_domain || "Career Progression Plan"}
        </h1>
        <p className="profile-subline">
          {[profile.name, profile.education].filter(Boolean).join(" — ")}
        </p>
        <div className="chip-group" aria-label="Current skills">
          {(profile.current_skills || []).map((skill) => (
            <span key={skill} className="chip">
              {skill}
            </span>
          ))}
        </div>
      </div>

      <div className="profile-progress-box">
        <div className="progress-header">
          <span>Overall Progress</span>
          <strong>{progressStats.pct}%</strong>
        </div>
        <div
          className="progress-track"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={progressStats.pct}
        >
          <div
            className="progress-fill"
            style={{ width: `${progressStats.pct}%` }}
          />
        </div>
        <p className="progress-stats">
          {progressStats.completedTopics}/{progressStats.totalTopics} topics ·{" "}
          {progressStats.completedChecklist}/{progressStats.totalChecklist} weekly sprints
        </p>
      </div>
    </section>
  );
}
