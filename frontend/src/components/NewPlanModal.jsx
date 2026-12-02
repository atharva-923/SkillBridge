import { useEffect, useRef, useState } from "react";
import { fetchJobStatus, startPlanGeneration } from "../api.js";

export default function NewPlanModal({ open, onClose, onCreated }) {
  const [name, setName] = useState("");
  const [education, setEducation] = useState("");
  const [currentSkills, setCurrentSkills] = useState("");
  const [targetDomain, setTargetDomain] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [stageLabel, setStageLabel] = useState("");
  const [error, setError] = useState("");
  const pollRef = useRef(null);

  useEffect(() => {
    return () => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
      }
    };
  }, []);

  if (!open) return null;

  function handleClose() {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    setSubmitting(false);
    setError("");
    onClose();
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    setStageLabel("Starting career assessment...");

    try {
      const res = await startPlanGeneration({
        name: name.trim(),
        education: education.trim(),
        current_skills: currentSkills.trim(),
        target_domain: targetDomain.trim(),
      });
      const jobId = res.job.job_id;

      pollRef.current = setInterval(async () => {
        try {
          const poll = await fetchJobStatus(jobId);
          const job = poll.job;
          setStageLabel(job.stage_label || "Building career plan...");

          if (job.status === "completed") {
            clearInterval(pollRef.current);
            pollRef.current = null;
            setSubmitting(false);
            setName("");
            setEducation("");
            setCurrentSkills("");
            setTargetDomain("");
            onCreated(job.slug);
          } else if (job.status === "failed") {
            clearInterval(pollRef.current);
            pollRef.current = null;
            setSubmitting(false);
            setError(
              job.error ||
                "We couldn't build the plan right now. Please try again."
            );
          }
        } catch (pollErr) {
          clearInterval(pollRef.current);
          pollRef.current = null;
          setSubmitting(false);
          setError(pollErr.message);
        }
      }, 1500);
    } catch (err) {
      setSubmitting(false);
      setError(err.message);
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="modalTitle"
    >
      <div className="modal card">
        <div className="modal-header">
          <h2 id="modalTitle">Create New Career Plan</h2>
          <button
            type="button"
            className="alert-close"
            aria-label="Close dialog"
            onClick={handleClose}
          >
            &times;
          </button>
        </div>

        <form className="modal-form" onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="inputName">Full Name</label>
            <input
              id="inputName"
              type="text"
              required
              maxLength={120}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Atharva Patil"
            />
          </div>

          <div className="field">
            <label htmlFor="inputEducation">Education or Background</label>
            <input
              id="inputEducation"
              type="text"
              required
              maxLength={200}
              value={education}
              onChange={(e) => setEducation(e.target.value)}
              placeholder="e.g. B.Tech in Computer Science"
            />
          </div>

          <div className="field">
            <label htmlFor="inputSkills">Current Skills (comma-separated)</label>
            <textarea
              id="inputSkills"
              rows={3}
              required
              maxLength={800}
              value={currentSkills}
              onChange={(e) => setCurrentSkills(e.target.value)}
              placeholder="e.g. Python, SQL, Git, HTML, CSS"
            />
          </div>

          <div className="field">
            <label htmlFor="inputDomain">Target Role or Domain</label>
            <input
              id="inputDomain"
              type="text"
              required
              maxLength={200}
              value={targetDomain}
              onChange={(e) => setTargetDomain(e.target.value)}
              placeholder="e.g. Full Stack Developer"
            />
          </div>

          {submitting && (
            <div className="gen-status">
              <div className="spinner spinner-sm" aria-hidden="true" />
              <div>
                <strong>{stageLabel}</strong>
                <p className="hint-text">
                  This usually takes about 30 to 60 seconds.
                </p>
              </div>
            </div>
          )}

          {error && <p className="form-error">{error}</p>}

          <div className="modal-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleClose}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting}
            >
              Build Career Plan
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
