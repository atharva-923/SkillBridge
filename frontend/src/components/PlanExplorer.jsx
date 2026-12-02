import { useState } from "react";
import { explorePlan } from "../api.js";

const QUICK_LOOKUPS = [
  { label: "First 4 weeks", query: "What should I focus on in the first 4 weeks?" },
  { label: "Top skill gaps", query: "Which critical skill gaps have the highest priority?" },
  { label: "Best starter project", query: "Which portfolio project best leverages my existing skills?" },
  { label: "Interview focus", query: "Summarize the key technical interview topics I need to prepare." },
];

export default function PlanExplorer({ slug, onSelectTab, onError }) {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  async function runQuery(text) {
    setLoading(true);
    try {
      const res = await explorePlan(slug, text);
      setResult(res.result);
    } catch (err) {
      onError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    runQuery(query);
  }

  return (
    <section className="explore-bar card" aria-label="Search and explore career plan">
      <form className="explore-form" onSubmit={handleSubmit}>
        <label htmlFor="exploreInput" className="sr-only">
          Search your career plan
        </label>
        <input
          id="exploreInput"
          className="explore-input"
          type="text"
          maxLength={500}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search your plan or ask a question (e.g. Which backend skills should I prioritize first?)"
          autoComplete="off"
        />
        <button className="btn btn-primary" type="submit" disabled={loading}>
          {loading ? "Searching..." : "Explore"}
        </button>
      </form>

      <div className="quick-queries" aria-label="Suggested lookups">
        <span className="quick-label">Quick lookups:</span>
        {QUICK_LOOKUPS.map((item) => (
          <button
            key={item.label}
            type="button"
            className="quick-chip"
            disabled={loading}
            onClick={() => {
              setQuery(item.query);
              runQuery(item.query);
            }}
          >
            {item.label}
          </button>
        ))}
      </div>

      {result && (
        <div className="explore-result">
          <div className="explore-result-header">
            <span className="explore-result-title">Plan Insight</span>
            <button
              type="button"
              className="btn-link"
              onClick={() => {
                setResult(null);
                setQuery("");
              }}
            >
              Clear
            </button>
          </div>
          <p className="explore-answer">{result.answer}</p>
          {result.key_points?.length > 0 && (
            <ul className="explore-points">
              {result.key_points.map((pt, idx) => (
                <li key={idx}>{pt}</li>
              ))}
            </ul>
          )}
          {result.related_sections?.length > 0 && (
            <div className="explore-sections">
              {result.related_sections.map((sec, idx) => (
                <button
                  key={idx}
                  type="button"
                  className="section-jump"
                  onClick={() => onSelectTab(sec.tab)}
                >
                  View: {sec.label}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
