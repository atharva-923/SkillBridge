import { useCallback, useEffect, useMemo, useState } from "react";
import { deletePlan, fetchPlan, fetchPlans, updatePlanProgress } from "./api.js";
import InterviewTab from "./components/InterviewTab.jsx";
import NewPlanModal from "./components/NewPlanModal.jsx";
import OverviewTab from "./components/OverviewTab.jsx";
import PlanExplorer from "./components/PlanExplorer.jsx";
import ProfileBanner from "./components/ProfileBanner.jsx";
import ProjectsTab from "./components/ProjectsTab.jsx";
import RoadmapTab from "./components/RoadmapTab.jsx";

const TABS = [
  { id: "overview", label: "Overview & Gaps" },
  { id: "roadmap", label: "Learning Roadmap" },
  { id: "projects", label: "Portfolio Projects" },
  { id: "interview", label: "Interview Readiness" },
];

export default function App() {
  const [plans, setPlans] = useState([]);
  const [currentPlan, setCurrentPlan] = useState(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [alertMessage, setAlertMessage] = useState("");
  const [modalOpen, setModalOpen] = useState(false);

  const loadPlanDetail = useCallback(async (slug) => {
    setLoading(true);
    setAlertMessage("");
    try {
      const res = await fetchPlan(slug);
      setCurrentPlan(res.plan);
    } catch (err) {
      setAlertMessage(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  const refreshPlans = useCallback(
    async (preferredSlug = null) => {
      setLoading(true);
      setAlertMessage("");
      try {
        const res = await fetchPlans();
        const list = res.plans || [];
        setPlans(list);
        if (list.length === 0) {
          setCurrentPlan(null);
          setLoading(false);
          return;
        }
        const target =
          preferredSlug && list.some((p) => p.slug === preferredSlug)
            ? preferredSlug
            : list[0].slug;
        await loadPlanDetail(target);
      } catch (err) {
        setAlertMessage(err.message);
        setLoading(false);
      }
    },
    [loadPlanDetail]
  );

  useEffect(() => {
    refreshPlans();
  }, [refreshPlans]);

  async function handleToggleProgress(bucket, itemId) {
    if (!currentPlan) return;
    const prevProgress = currentPlan.progress || {};
    const existing = prevProgress[bucket] || [];
    const nextList = existing.includes(itemId)
      ? existing.filter((id) => id !== itemId)
      : [...existing, itemId];

    const optimistic = { ...prevProgress, [bucket]: nextList };
    setCurrentPlan({ ...currentPlan, progress: optimistic });

    try {
      const res = await updatePlanProgress(currentPlan.slug, optimistic);
      setCurrentPlan((prev) =>
        prev ? { ...prev, progress: res.progress } : prev
      );
    } catch (err) {
      setCurrentPlan((prev) =>
        prev ? { ...prev, progress: prevProgress } : prev
      );
      setAlertMessage(err.message);
    }
  }

  async function handleDeleteCurrentPlan() {
    if (!currentPlan) return;
    setAlertMessage("");
    try {
      await deletePlan(currentPlan.slug);
      setActiveTab("overview");
      await refreshPlans();
    } catch (err) {
      setAlertMessage(err.message);
    }
  }

  const progressStats = useMemo(() => {
    if (!currentPlan) {
      return {
        pct: 0,
        completedTopics: 0,
        totalTopics: 0,
        completedChecklist: 0,
        totalChecklist: 0,
      };
    }
    const progress = currentPlan.progress || {};
    const doneTopics = new Set(progress.completed_topics || []);
    const doneChecklist = new Set(progress.completed_checklist || []);
    const phases = currentPlan.roadmap?.phases || [];
    const checklist = currentPlan.interview?.checklist || [];

    const totalTopics = phases.reduce(
      (sum, phase) => sum + (phase.topics || []).length,
      0
    );
    const completedTopics = phases.reduce(
      (sum, phase) =>
        sum + (phase.topics || []).filter((t) => doneTopics.has(t.id)).length,
      0
    );
    const totalChecklist = checklist.length;
    const completedChecklist = checklist.filter((c) =>
      doneChecklist.has(c.id)
    ).length;

    const total = totalTopics + totalChecklist;
    const completed = completedTopics + completedChecklist;
    const pct = total > 0 ? Math.round((completed / total) * 100) : 0;

    return {
      pct,
      completedTopics,
      totalTopics,
      completedChecklist,
      totalChecklist,
    };
  }, [currentPlan]);

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">
              SB
            </span>
            <div>
              <span className="brand-name">SkillBridge</span>
              <span className="brand-tagline">
                Career Progression Workspace
              </span>
            </div>
          </div>

          <div className="topbar-actions">
            {plans.length > 0 && (
              <label className="plan-select-wrap" htmlFor="planSelect">
                <span className="sr-only">Select saved career plan</span>
                <select
                  id="planSelect"
                  className="plan-select"
                  value={currentPlan?.slug || plans[0]?.slug || ""}
                  onChange={(e) => loadPlanDetail(e.target.value)}
                >
                  {plans.map((p) => (
                    <option key={p.slug} value={p.slug}>
                      {p.name} — {p.target_domain}
                    </option>
                  ))}
                </select>
              </label>
            )}

            {currentPlan && (
              <>
                <a
                  className="btn btn-secondary"
                  href={`/api/plans/${encodeURIComponent(currentPlan.slug)}/export`}
                >
                  Export Plan
                </a>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={handleDeleteCurrentPlan}
                >
                  Remove Plan
                </button>
              </>
            )}

            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setModalOpen(true)}
            >
              + New Career Plan
            </button>
          </div>
        </div>
      </header>

      <main className="container">
        {alertMessage && (
          <div className="alert" role="alert">
            <span>{alertMessage}</span>
            <button
              type="button"
              className="alert-close"
              aria-label="Dismiss message"
              onClick={() => setAlertMessage("")}
            >
              &times;
            </button>
          </div>
        )}

        {loading && (
          <section className="loading-state card">
            <div className="spinner" aria-hidden="true" />
            <p>Loading your career workspace...</p>
          </section>
        )}

        {!loading && !currentPlan && (
          <section className="empty-state card">
            <h1>Build your personalized career roadmap</h1>
            <p>
              Enter your background, current skills, and target role to receive
              a tailored skill-gap breakdown, phased study roadmap, portfolio
              project specs, and interview preparation plan.
            </p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setModalOpen(true)}
            >
              Create Your First Plan
            </button>
          </section>
        )}

        {!loading && currentPlan && (
          <div>
            <ProfileBanner plan={currentPlan} progressStats={progressStats} />

            <PlanExplorer
              key={`explore_${currentPlan.slug}`}
              slug={currentPlan.slug}
              onSelectTab={setActiveTab}
              onError={setAlertMessage}
            />

            <nav className="tabs" role="tablist" aria-label="Career plan sections">
              {TABS.map((tab) => {
                const active = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    className={`tab${active ? " active" : ""}`}
                    onClick={() => setActiveTab(tab.id)}
                  >
                    {tab.label}
                  </button>
                );
              })}
            </nav>

            {activeTab === "overview" && (
              <OverviewTab
                plan={currentPlan}
                onSelectTab={setActiveTab}
                onError={setAlertMessage}
              />
            )}

            {activeTab === "roadmap" && (
              <RoadmapTab
                plan={currentPlan}
                onToggleProgress={handleToggleProgress}
              />
            )}

            {activeTab === "projects" && (
              <ProjectsTab plan={currentPlan} onError={setAlertMessage} />
            )}

            {activeTab === "interview" && (
              <InterviewTab
                plan={currentPlan}
                onToggleProgress={handleToggleProgress}
                onError={setAlertMessage}
              />
            )}
          </div>
        )}
      </main>

      <NewPlanModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={(slug) => {
          setModalOpen(false);
          setActiveTab("overview");
          refreshPlans(slug);
        }}
      />
    </>
  );
}
