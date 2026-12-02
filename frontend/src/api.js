async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  let data = {};
  try {
    data = await response.json();
  } catch {
    data = {};
  }
  if (!response.ok) {
    throw new Error(data.error || "Something went wrong. Please try again.");
  }
  return data;
}

export function fetchPlans() {
  return requestJson("/api/plans");
}

export function fetchPlan(slug) {
  return requestJson(`/api/plans/${encodeURIComponent(slug)}`);
}

export function deletePlan(slug) {
  return requestJson(`/api/plans/${encodeURIComponent(slug)}`, {
    method: "DELETE",
  });
}

export function updatePlanProgress(slug, progress) {
  return requestJson(`/api/plans/${encodeURIComponent(slug)}/progress`, {
    method: "PUT",
    body: JSON.stringify(progress),
  });
}

export function explorePlan(slug, query) {
  return requestJson(`/api/plans/${encodeURIComponent(slug)}/explore`, {
    method: "POST",
    body: JSON.stringify({ query }),
  });
}

export function analyzeNextFocus(slug) {
  return requestJson(`/api/plans/${encodeURIComponent(slug)}/focus`, {
    method: "POST",
  });
}

export function evaluatePracticeAnswer(slug, questionId, answer) {
  return requestJson(`/api/plans/${encodeURIComponent(slug)}/evaluate-answer`, {
    method: "POST",
    body: JSON.stringify({ question_id: questionId, answer }),
  });
}

export function startPlanGeneration(payload) {
  return requestJson("/api/plans/generate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchJobStatus(jobId) {
  return requestJson(`/api/jobs/${encodeURIComponent(jobId)}`);
}
