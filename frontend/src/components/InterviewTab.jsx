import { useState } from "react";
import { evaluatePracticeAnswer } from "../api.js";

function PracticeBox({ slug, questionId, onError }) {
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState(null);

  async function handleCheck() {
    setLoading(true);
    setFeedback(null);
    try {
      const res = await evaluatePracticeAnswer(slug, questionId, answer);
      setFeedback(res.result);
    } catch (err) {
      onError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="practice-box">
      <h4 className="sub-heading">Practice Your Response</h4>
      <textarea
        className="practice-textarea"
        rows={3}
        value={answer}
        onChange={(e) => setAnswer(e.target.value)}
        placeholder="Write how you would explain this in an interview..."
      />
      <button
        type="button"
        className="btn btn-secondary btn-sm"
        disabled={loading}
        onClick={handleCheck}
      >
        {loading ? "Reviewing..." : "Check Answer"}
      </button>

      {feedback && (
        <div className="practice-feedback">
          <div>
            <span
              className={`badge ${
                feedback.verdict === "Strong" ? "badge-good" : "badge-warn"
              }`}
            >
              Assessment: {feedback.verdict}
            </span>
          </div>

          {feedback.strengths?.length > 0 && (
            <>
              <strong style={{ display: "block", marginTop: "8px" }}>
                What worked well
              </strong>
              <ul>
                {feedback.strengths.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </>
          )}

          {feedback.missing_points?.length > 0 && (
            <>
              <strong style={{ display: "block", marginTop: "8px" }}>
                What to strengthen
              </strong>
              <ul>
                {feedback.missing_points.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </>
          )}

          {feedback.refined_example && (
            <>
              <strong style={{ display: "block", marginTop: "8px" }}>
                Sample polished phrasing
              </strong>
              <p style={{ margin: "4px 0 0" }}>{feedback.refined_example}</p>
            </>
          )}
        </div>
      )}
    </div>
  );
}

export default function InterviewTab({ plan, onToggleProgress, onError }) {
  const interview = plan.interview || {};
  const questions = interview.questions || [];
  const systemDesign = interview.system_design || {};
  const star = interview.star_story || {};
  const checklist = interview.checklist || [];
  const doneChecklist = new Set(plan.progress?.completed_checklist || []);

  const [openQuestionId, setOpenQuestionId] = useState(
    questions[0]?.id || null
  );

  const completedCount = checklist.filter((c) => doneChecklist.has(c.id)).length;

  return (
    <div className="stack">
      <article className="card">
        <div className="card-header">
          <h2>Technical Interview Questions</h2>
          <span className="hint-text">
            Expand a question to review the answer or practice your own response
          </span>
        </div>

        <div className="accordion-list">
          {questions.map((q) => {
            const isOpen = openQuestionId === q.id;
            return (
              <div key={q.id} className="qa-item">
                <button
                  type="button"
                  className="qa-trigger"
                  aria-expanded={isOpen}
                  onClick={() => setOpenQuestionId(isOpen ? null : q.id)}
                >
                  <span>
                    {q.number}. {q.question}
                  </span>
                  <span className="btn-link">
                    {isOpen ? "Hide" : "Review"}
                  </span>
                </button>
                {isOpen && (
                  <div className="qa-body">
                    {q.concept && (
                      <div className="qa-concept">
                        Core concept: {q.concept}
                      </div>
                    )}
                    <p style={{ margin: 0 }}>{q.expected_answer}</p>
                    <PracticeBox
                      slug={plan.slug}
                      questionId={q.id}
                      onError={onError}
                    />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </article>

      <div className="grid-2">
        <article className="card">
          <div className="card-header">
            <h2>System Design Scenario</h2>
          </div>
          <p className="scenario-text">
            {systemDesign.scenario || "No scenario included."}
          </p>
          <ol className="step-list">
            {(systemDesign.approach || []).map((step, idx) => (
              <li key={idx}>{step}</li>
            ))}
          </ol>
          {systemDesign.scenario && (
            <PracticeBox
              slug={plan.slug}
              questionId="system_design"
              onError={onError}
            />
          )}
        </article>

        <article className="card">
          <div className="card-header">
            <h2>Behavioral Storytelling (STAR)</h2>
          </div>
          <div className="star-grid">
            {star.situation && (
              <div className="star-block">
                <strong>Situation</strong>
                <p style={{ margin: "3px 0 0" }}>{star.situation}</p>
              </div>
            )}
            {star.task && (
              <div className="star-block">
                <strong>Task</strong>
                <p style={{ margin: "3px 0 0" }}>{star.task}</p>
              </div>
            )}
            {star.action?.length > 0 && (
              <div className="star-block">
                <strong>Action</strong>
                <ol className="step-list">
                  {star.action.map((step, idx) => (
                    <li key={idx}>{step}</li>
                  ))}
                </ol>
              </div>
            )}
            {star.result && (
              <div className="star-block">
                <strong>Result</strong>
                <p style={{ margin: "3px 0 0" }}>{star.result}</p>
              </div>
            )}
          </div>
        </article>
      </div>

      <article className="card">
        <div className="card-header">
          <h2>30-Day Preparation Checklist</h2>
          <span className="count-pill">
            {completedCount} / {checklist.length}
          </span>
        </div>

        <div className="checklist-grid">
          {checklist.map((chk) => {
            const checked = doneChecklist.has(chk.id);
            return (
              <div
                key={chk.id}
                className={`checklist-card${checked ? " done" : ""}`}
              >
                <label className="check-item">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() =>
                      onToggleProgress("completed_checklist", chk.id)
                    }
                  />
                  <strong>
                    Week {chk.week}: {chk.focus}
                  </strong>
                </label>
                {chk.tasks?.length > 0 && (
                  <ul>
                    {chk.tasks.map((task, idx) => (
                      <li key={idx}>{task}</li>
                    ))}
                  </ul>
                )}
              </div>
            );
          })}
        </div>
      </article>
    </div>
  );
}
