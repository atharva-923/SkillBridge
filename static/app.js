(() => {
  const state = {
    plans: [],
    currentSlug: null,
    plan: null,
    activeTab: "overview",
    pollTimer: null,
  };

  const els = {
    planSelect: document.getElementById("planSelect"),
    exportBtn: document.getElementById("exportBtn"),
    newPlanBtn: document.getElementById("newPlanBtn"),
    emptyNewPlanBtn: document.getElementById("emptyNewPlanBtn"),
    globalAlert: document.getElementById("globalAlert"),
    globalAlertText: document.getElementById("globalAlertText"),
    globalAlertClose: document.getElementById("globalAlertClose"),
    emptyState: document.getElementById("emptyState"),
    loadingState: document.getElementById("loadingState"),
    workspace: document.getElementById("workspace"),

    readinessBadge: document.getElementById("readinessBadge"),
    generatedOn: document.getElementById("generatedOn"),
    candidateRole: document.getElementById("candidateRole"),
    candidateSubline: document.getElementById("candidateSubline"),
    currentSkillsList: document.getElementById("currentSkillsList"),
    progressPercent: document.getElementById("progressPercent"),
    progressBar: document.getElementById("progressBar"),
    progressFill: document.getElementById("progressFill"),
    progressStats: document.getElementById("progressStats"),

    exploreForm: document.getElementById("exploreForm"),
    exploreInput: document.getElementById("exploreInput"),
    exploreSubmitBtn: document.getElementById("exploreSubmitBtn"),
    exploreResult: document.getElementById("exploreResult"),
    exploreAnswer: document.getElementById("exploreAnswer"),
    exploreKeyPoints: document.getElementById("exploreKeyPoints"),
    exploreSections: document.getElementById("exploreSections"),
    exploreClearBtn: document.getElementById("exploreClearBtn"),

    refreshFocusBtn: document.getElementById("refreshFocusBtn"),
    readinessRationale: document.getElementById("readinessRationale"),
    focusPanel: document.getElementById("focusPanel"),
    focusPlaceholder: document.getElementById("focusPlaceholder"),
    focusSummary: document.getElementById("focusSummary"),
    focusSteps: document.getElementById("focusSteps"),
    focusProjectNote: document.getElementById("focusProjectNote"),

    priorityList: document.getElementById("priorityList"),
    strengthsList: document.getElementById("strengthsList"),
    gapsList: document.getElementById("gapsList"),
    strengthsCount: document.getElementById("strengthsCount"),
    gapsCount: document.getElementById("gapsCount"),

    roadmapPhases: document.getElementById("roadmapPhases"),
    projectsContainer: document.getElementById("projectsContainer"),
    interviewQuestions: document.getElementById("interviewQuestions"),
    systemDesignScenario: document.getElementById("systemDesignScenario"),
    systemDesignApproach: document.getElementById("systemDesignApproach"),
    systemDesignPractice: document.getElementById("systemDesignPractice"),
    starStoryContent: document.getElementById("starStoryContent"),
    checklistContainer: document.getElementById("checklistContainer"),
    checklistProgressLabel: document.getElementById("checklistProgressLabel"),

    newPlanModal: document.getElementById("newPlanModal"),
    closeModalBtn: document.getElementById("closeModalBtn"),
    cancelModalBtn: document.getElementById("cancelModalBtn"),
    newPlanForm: document.getElementById("newPlanForm"),
    submitPlanBtn: document.getElementById("submitPlanBtn"),
    generationStatus: document.getElementById("generationStatus"),
    genStageLabel: document.getElementById("genStageLabel"),
    modalError: document.getElementById("modalError"),
  };

  function showAlert(message) {
    els.globalAlertText.textContent = message;
    els.globalAlert.hidden = false;
  }

  function hideAlert() {
    els.globalAlert.hidden = true;
  }

  async function apiJson(url, options = {}) {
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

  function clearChildren(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".tab").forEach((btn) => {
      const active = btn.dataset.tab === tabName;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      const active = panel.id === `panel-${tabName}`;
      panel.classList.toggle("active", active);
      panel.hidden = !active;
    });
  }

  function computeProgressSummary(plan) {
    const progress = plan.progress || {};
    const doneTopics = new Set(progress.completed_topics || []);
    const doneChecklist = new Set(progress.completed_checklist || []);

    const totalTopics = (plan.roadmap?.phases || []).reduce(
      (sum, phase) => sum + (phase.topics || []).length,
      0
    );
    const totalChecklist = (plan.interview?.checklist || []).length;

    const completedTopicsCount = (plan.roadmap?.phases || []).reduce(
      (sum, phase) =>
        sum + (phase.topics || []).filter((t) => doneTopics.has(t.id)).length,
      0
    );
    const completedChecklistCount = (plan.interview?.checklist || []).filter((c) =>
      doneChecklist.has(c.id)
    ).length;

    const total = totalTopics + totalChecklist;
    const completed = completedTopicsCount + completedChecklistCount;
    const pct = total > 0 ? Math.round((completed / total) * 100) : 0;

    return {
      pct,
      completedTopicsCount,
      totalTopics,
      completedChecklistCount,
      totalChecklist,
    };
  }

  function updateProgressUI() {
    if (!state.plan) return;
    const stats = computeProgressSummary(state.plan);
    els.progressPercent.textContent = `${stats.pct}%`;
    els.progressFill.style.width = `${stats.pct}%`;
    els.progressBar.setAttribute("aria-valuenow", String(stats.pct));
    els.progressStats.textContent = `${stats.completedTopicsCount}/${stats.totalTopics} topics · ${stats.completedChecklistCount}/${stats.totalChecklist} weekly sprints`;
    els.checklistProgressLabel.textContent = `${stats.completedChecklistCount} / ${stats.totalChecklist}`;
  }

  async function saveProgress() {
    if (!state.plan) return;
    try {
      const res = await apiJson(`/api/plans/${encodeURIComponent(state.plan.slug)}/progress`, {
        method: "PUT",
        body: JSON.stringify(state.plan.progress),
      });
      state.plan.progress = res.progress;
      updateProgressUI();
    } catch (err) {
      showAlert(err.message);
    }
  }

  function toggleProgressId(bucket, id) {
    const list = state.plan.progress[bucket] || [];
    const idx = list.indexOf(id);
    if (idx >= 0) {
      list.splice(idx, 1);
    } else {
      list.push(id);
    }
    state.plan.progress[bucket] = list;
    saveProgress();
  }

  function renderProfileBanner(plan) {
    const profile = plan.profile || {};
    const readiness = plan.skill_analysis?.readiness || {};

    els.candidateRole.textContent = profile.target_domain || "Career Progression Plan";
    const subParts = [profile.name, profile.education].filter(Boolean);
    els.candidateSubline.textContent = subParts.join(" — ");
    els.generatedOn.textContent = profile.generated_on ? `Updated ${profile.generated_on}` : "";

    const level = readiness.level || "Assessing";
    els.readinessBadge.textContent = `Readiness: ${level}`;
    els.readinessBadge.className = "badge";
    if (/ready|intermediate|transition/i.test(level)) {
      els.readinessBadge.classList.add("badge-good");
    } else {
      els.readinessBadge.classList.add("badge-warn");
    }

    clearChildren(els.currentSkillsList);
    (profile.current_skills || []).forEach((skill) => {
      const span = document.createElement("span");
      span.className = "chip";
      span.textContent = skill;
      els.currentSkillsList.appendChild(span);
    });

    updateProgressUI();
  }

  function renderOverview(plan) {
    const analysis = plan.skill_analysis || {};
    els.readinessRationale.textContent =
      analysis.readiness?.rationale || "Review your strengths, gaps, and priorities below.";

    clearChildren(els.priorityList);
    (analysis.priorities || []).forEach((item) => {
      const li = document.createElement("li");
      const strong = document.createElement("strong");
      strong.textContent = item.title;
      li.appendChild(strong);
      if (item.description) {
        const desc = document.createElement("span");
        desc.textContent = item.description;
        li.appendChild(desc);
      }
      els.priorityList.appendChild(li);
    });

    const renderDetailList = (container, countNode, items) => {
      clearChildren(container);
      countNode.textContent = String(items.length);
      items.forEach((item) => {
        const li = document.createElement("li");
        const strong = document.createElement("strong");
        strong.textContent = item.title;
        li.appendChild(strong);
        if (item.description) {
          const span = document.createElement("span");
          span.textContent = item.description;
          li.appendChild(span);
        }
        container.appendChild(li);
      });
    };

    renderDetailList(els.strengthsList, els.strengthsCount, analysis.strengths || []);
    renderDetailList(els.gapsList, els.gapsCount, analysis.gaps || []);

    els.focusPanel.hidden = true;
    els.focusPlaceholder.hidden = false;
  }

  function renderRoadmap(plan) {
    clearChildren(els.roadmapPhases);
    const phases = plan.roadmap?.phases || [];
    const doneTopics = new Set(plan.progress?.completed_topics || []);
    const doneMilestones = new Set(plan.progress?.completed_milestones || []);

    if (phases.length === 0) {
      const empty = document.createElement("div");
      empty.className = "card";
      empty.textContent = "No learning roadmap phases were found in this plan.";
      els.roadmapPhases.appendChild(empty);
      return;
    }

    phases.forEach((phase) => {
      const card = document.createElement("article");
      card.className = "card";

      const head = document.createElement("div");
      head.className = "phase-card-head";
      const title = document.createElement("h2");
      title.textContent = phase.title;
      head.appendChild(title);
      if (phase.duration) {
        const dur = document.createElement("span");
        dur.className = "count-pill";
        dur.textContent = phase.duration;
        head.appendChild(dur);
      }
      card.appendChild(head);

      const grid = document.createElement("div");
      grid.className = "phase-grid";

      // Topics column
      const topicsCol = document.createElement("div");
      const topicsHeading = document.createElement("h3");
      topicsHeading.className = "sub-heading";
      topicsHeading.textContent = "Core Topics";
      topicsCol.appendChild(topicsHeading);

      const topicList = document.createElement("ul");
      topicList.className = "check-list";
      (phase.topics || []).forEach((topic) => {
        const li = document.createElement("li");
        const label = document.createElement("label");
        label.className = `check-item${doneTopics.has(topic.id) ? " done" : ""}`;

        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = doneTopics.has(topic.id);
        cb.addEventListener("change", () => {
          label.classList.toggle("done", cb.checked);
          toggleProgressId("completed_topics", topic.id);
        });

        const textSpan = document.createElement("span");
        textSpan.textContent = topic.text;
        label.append(cb, textSpan);
        li.appendChild(label);
        topicList.appendChild(li);
      });
      topicsCol.appendChild(topicList);

      // Resources + Milestones column
      const rightCol = document.createElement("div");
      if ((phase.resources || []).length > 0) {
        const resHeading = document.createElement("h3");
        resHeading.className = "sub-heading";
        resHeading.textContent = "Recommended Resources";
        rightCol.appendChild(resHeading);

        const resList = document.createElement("ul");
        resList.className = "resource-list";
        phase.resources.forEach((res) => {
          const li = document.createElement("li");
          if (res.url) {
            const a = document.createElement("a");
            a.href = res.url;
            a.target = "_blank";
            a.rel = "noopener noreferrer";
            a.textContent = res.label || res.url;
            li.appendChild(a);
          } else {
            li.textContent = res.label;
          }
          resList.appendChild(li);
        });
        rightCol.appendChild(resList);
      }

      if ((phase.milestones || []).length > 0) {
        const msHeading = document.createElement("h3");
        msHeading.className = "sub-heading";
        msHeading.textContent = "Measurable Milestones";
        rightCol.appendChild(msHeading);

        const msList = document.createElement("ul");
        msList.className = "check-list";
        phase.milestones.forEach((ms) => {
          const li = document.createElement("li");
          const label = document.createElement("label");
          label.className = `check-item${doneMilestones.has(ms.id) ? " done" : ""}`;

          const cb = document.createElement("input");
          cb.type = "checkbox";
          cb.checked = doneMilestones.has(ms.id);
          cb.addEventListener("change", () => {
            label.classList.toggle("done", cb.checked);
            toggleProgressId("completed_milestones", ms.id);
          });

          const textSpan = document.createElement("span");
          textSpan.textContent = ms.text;
          label.append(cb, textSpan);
          li.appendChild(label);
          msList.appendChild(li);
        });
        rightCol.appendChild(msList);
      }

      grid.append(topicsCol, rightCol);
      card.appendChild(grid);
      els.roadmapPhases.appendChild(card);
    });
  }

  function renderProjects(plan) {
    clearChildren(els.projectsContainer);
    const projects = plan.projects?.projects || [];

    if (projects.length === 0) {
      const empty = document.createElement("div");
      empty.className = "card";
      empty.textContent = "No portfolio projects were found in this plan.";
      els.projectsContainer.appendChild(empty);
      return;
    }

    projects.forEach((proj) => {
      const card = document.createElement("article");
      card.className = "card";

      const head = document.createElement("div");
      head.className = "card-header";
      const h2 = document.createElement("h2");
      h2.textContent = `Project ${proj.number}: ${proj.title}`;
      head.appendChild(h2);
      card.appendChild(head);

      if (proj.problem_statement) {
        const problem = document.createElement("p");
        problem.className = "project-problem";
        problem.textContent = proj.problem_statement;
        card.appendChild(problem);
      }

      const cols = document.createElement("div");
      cols.className = "project-columns";

      const stackCol = document.createElement("div");
      const stackH = document.createElement("h3");
      stackH.className = "sub-heading";
      stackH.textContent = "Technology Stack";
      stackCol.appendChild(stackH);
      const stackList = document.createElement("ul");
      stackList.className = "detail-list";
      (proj.tech_stack || []).forEach((line) => {
        const li = document.createElement("li");
        li.textContent = line;
        stackList.appendChild(li);
      });
      stackCol.appendChild(stackList);

      const stepsCol = document.createElement("div");
      const stepsH = document.createElement("h3");
      stepsH.className = "sub-heading";
      stepsH.textContent = "Implementation Blueprint";
      stepsCol.appendChild(stepsH);
      const stepsList = document.createElement("ol");
      stepsList.className = "step-list";
      (proj.steps || []).forEach((s) => {
        const li = document.createElement("li");
        li.textContent = s;
        stepsList.appendChild(li);
      });
      stepsCol.appendChild(stepsList);

      cols.append(stackCol, stepsCol);
      card.appendChild(cols);

      if ((proj.resume_bullets || []).length > 0) {
        const bulletBox = document.createElement("div");
        bulletBox.className = "bullet-box";
        const bHeading = document.createElement("h3");
        bHeading.className = "sub-heading";
        bHeading.textContent = "Resume Impact Statements";
        bulletBox.appendChild(bHeading);

        proj.resume_bullets.forEach((bullet) => {
          const row = document.createElement("div");
          row.className = "bullet-row";
          const span = document.createElement("span");
          span.textContent = bullet;
          const copyBtn = document.createElement("button");
          copyBtn.type = "button";
          copyBtn.className = "btn btn-secondary btn-sm";
          copyBtn.textContent = "Copy";
          copyBtn.addEventListener("click", async () => {
            try {
              await navigator.clipboard.writeText(bullet);
              copyBtn.textContent = "Copied";
              setTimeout(() => {
                copyBtn.textContent = "Copy";
              }, 1400);
            } catch {
              showAlert("Copy failed. You can select and copy the text directly.");
            }
          });
          row.append(span, copyBtn);
          bulletBox.appendChild(row);
        });
        card.appendChild(bulletBox);
      }

      els.projectsContainer.appendChild(card);
    });
  }

  function createPracticeEvaluator(questionId) {
    const wrap = document.createElement("div");
    wrap.className = "practice-box";

    const label = document.createElement("h4");
    label.className = "sub-heading";
    label.textContent = "Practice Your Response";

    const textarea = document.createElement("textarea");
    textarea.className = "practice-textarea";
    textarea.rows = 3;
    textarea.placeholder = "Write how you would explain this in an interview...";

    const submitBtn = document.createElement("button");
    submitBtn.type = "button";
    submitBtn.className = "btn btn-secondary btn-sm";
    submitBtn.textContent = "Check Answer";

    const feedbackBox = document.createElement("div");
    feedbackBox.className = "practice-feedback";
    feedbackBox.hidden = true;

    submitBtn.addEventListener("click", async () => {
      if (!state.plan) return;
      submitBtn.disabled = true;
      submitBtn.textContent = "Reviewing...";
      feedbackBox.hidden = true;
      try {
        const res = await apiJson(
          `/api/plans/${encodeURIComponent(state.plan.slug)}/evaluate-answer`,
          {
            method: "POST",
            body: JSON.stringify({
              question_id: questionId,
              answer: textarea.value,
            }),
          }
        );
        const fb = res.result;
        clearChildren(feedbackBox);

        const verdict = document.createElement("div");
        verdict.innerHTML = "";
        const badge = document.createElement("span");
        badge.className = `badge ${fb.verdict === "Strong" ? "badge-good" : "badge-warn"}`;
        badge.textContent = `Assessment: ${fb.verdict}`;
        verdict.appendChild(badge);
        feedbackBox.appendChild(verdict);

        const appendGroup = (title, items) => {
          if (!items || items.length === 0) return;
          const p = document.createElement("strong");
          p.textContent = title;
          p.style.display = "block";
          p.style.marginTop = "8px";
          const ul = document.createElement("ul");
          items.forEach((txt) => {
            const li = document.createElement("li");
            li.textContent = txt;
            ul.appendChild(li);
          });
          feedbackBox.append(p, ul);
        };

        appendGroup("What worked well", fb.strengths);
        appendGroup("What to strengthen", fb.missing_points);

        if (fb.refined_example) {
          const refTitle = document.createElement("strong");
          refTitle.textContent = "Sample polished phrasing";
          refTitle.style.display = "block";
          refTitle.style.marginTop = "8px";
          const refText = document.createElement("p");
          refText.style.margin = "4px 0 0";
          refText.textContent = fb.refined_example;
          feedbackBox.append(refTitle, refText);
        }

        feedbackBox.hidden = false;
      } catch (err) {
        showAlert(err.message);
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Check Answer";
      }
    });

    wrap.append(label, textarea, submitBtn, feedbackBox);
    return wrap;
  }

  function renderInterview(plan) {
    const interview = plan.interview || {};
    clearChildren(els.interviewQuestions);

    (interview.questions || []).forEach((q, idx) => {
      const item = document.createElement("div");
      item.className = "qa-item";

      const trigger = document.createElement("button");
      trigger.type = "button";
      trigger.className = "qa-trigger";
      trigger.setAttribute("aria-expanded", idx === 0 ? "true" : "false");

      const qText = document.createElement("span");
      qText.textContent = `${q.number}. ${q.question}`;
      const indicator = document.createElement("span");
      indicator.textContent = idx === 0 ? "Hide" : "Review";
      indicator.className = "btn-link";
      trigger.append(qText, indicator);

      const body = document.createElement("div");
      body.className = "qa-body";
      body.hidden = idx !== 0;

      if (q.concept) {
        const concept = document.createElement("div");
        concept.className = "qa-concept";
        concept.textContent = `Core concept: ${q.concept}`;
        body.appendChild(concept);
      }

      const ans = document.createElement("p");
      ans.style.margin = "0";
      ans.textContent = q.expected_answer;
      body.appendChild(ans);
      body.appendChild(createPracticeEvaluator(q.id));

      trigger.addEventListener("click", () => {
        const open = body.hidden;
        body.hidden = !open;
        trigger.setAttribute("aria-expanded", open ? "true" : "false");
        indicator.textContent = open ? "Hide" : "Review";
      });

      item.append(trigger, body);
      els.interviewQuestions.appendChild(item);
    });

    // System Design
    const sd = interview.system_design || {};
    els.systemDesignScenario.textContent = sd.scenario || "No scenario included.";
    clearChildren(els.systemDesignApproach);
    (sd.approach || []).forEach((step) => {
      const li = document.createElement("li");
      li.textContent = step;
      els.systemDesignApproach.appendChild(li);
    });
    clearChildren(els.systemDesignPractice);
    if (sd.scenario) {
      els.systemDesignPractice.appendChild(createPracticeEvaluator("system_design"));
    }

    // STAR Story
    const star = interview.star_story || {};
    clearChildren(els.starStoryContent);
    const addStarBlock = (label, value) => {
      if (!value || (Array.isArray(value) && value.length === 0)) return;
      const div = document.createElement("div");
      div.className = "star-block";
      const strong = document.createElement("strong");
      strong.textContent = label;
      div.appendChild(strong);
      if (Array.isArray(value)) {
        const ol = document.createElement("ol");
        ol.className = "step-list";
        value.forEach((v) => {
          const li = document.createElement("li");
          li.textContent = v;
          ol.appendChild(li);
        });
        div.appendChild(ol);
      } else {
        const p = document.createElement("p");
        p.style.margin = "3px 0 0";
        p.textContent = value;
        div.appendChild(p);
      }
      els.starStoryContent.appendChild(div);
    };
    addStarBlock("Situation", star.situation);
    addStarBlock("Task", star.task);
    addStarBlock("Action", star.action);
    addStarBlock("Result", star.result);

    // 30-day Checklist
    clearChildren(els.checklistContainer);
    const doneChk = new Set(plan.progress?.completed_checklist || []);
    (interview.checklist || []).forEach((chk) => {
      const card = document.createElement("div");
      card.className = `checklist-card${doneChk.has(chk.id) ? " done" : ""}`;

      const label = document.createElement("label");
      label.className = "check-item";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = doneChk.has(chk.id);
      cb.addEventListener("change", () => {
        card.classList.toggle("done", cb.checked);
        toggleProgressId("completed_checklist", chk.id);
      });

      const title = document.createElement("strong");
      title.textContent = `Week ${chk.week}: ${chk.focus}`;
      label.append(cb, title);
      card.appendChild(label);

      if ((chk.tasks || []).length > 0) {
        const ul = document.createElement("ul");
        chk.tasks.forEach((t) => {
          const li = document.createElement("li");
          li.textContent = t;
          ul.appendChild(li);
        });
        card.appendChild(ul);
      }
      els.checklistContainer.appendChild(card);
    });
  }

  function renderPlan(plan) {
    state.plan = plan;
    els.exportBtn.href = `/api/plans/${encodeURIComponent(plan.slug)}/export`;
    els.exportBtn.hidden = false;
    els.exploreResult.hidden = true;
    els.exploreInput.value = "";

    renderProfileBanner(plan);
    renderOverview(plan);
    renderRoadmap(plan);
    renderProjects(plan);
    renderInterview(plan);

    els.emptyState.hidden = true;
    els.loadingState.hidden = true;
    els.workspace.hidden = false;
  }

  async function loadPlanBySlug(slug) {
    hideAlert();
    els.loadingState.hidden = false;
    els.workspace.hidden = true;
    try {
      const res = await apiJson(`/api/plans/${encodeURIComponent(slug)}`);
      state.currentSlug = slug;
      els.planSelect.value = slug;
      renderPlan(res.plan);
    } catch (err) {
      els.loadingState.hidden = true;
      showAlert(err.message);
    }
  }

  async function refreshPlanList(preferredSlug = null) {
    els.loadingState.hidden = false;
    try {
      const res = await apiJson("/api/plans");
      state.plans = res.plans || [];
      clearChildren(els.planSelect);

      if (state.plans.length === 0) {
        els.planSelect.hidden = true;
        els.exportBtn.hidden = true;
        els.loadingState.hidden = true;
        els.workspace.hidden = true;
        els.emptyState.hidden = false;
        return;
      }

      els.planSelect.hidden = false;
      state.plans.forEach((p) => {
        const opt = document.createElement("option");
        opt.value = p.slug;
        opt.textContent = `${p.name} — ${p.target_domain}`;
        els.planSelect.appendChild(opt);
      });

      const targetSlug =
        preferredSlug && state.plans.some((p) => p.slug === preferredSlug)
          ? preferredSlug
          : state.plans[0].slug;

      await loadPlanBySlug(targetSlug);
    } catch (err) {
      els.loadingState.hidden = true;
      showAlert(err.message);
    }
  }

  async function runExploreQuery(queryText) {
    if (!state.plan) return;
    hideAlert();
    els.exploreSubmitBtn.disabled = true;
    els.exploreSubmitBtn.textContent = "Searching...";
    try {
      const res = await apiJson(
        `/api/plans/${encodeURIComponent(state.plan.slug)}/explore`,
        {
          method: "POST",
          body: JSON.stringify({ query: queryText }),
        }
      );
      const data = res.result;
      els.exploreAnswer.textContent = data.answer;

      clearChildren(els.exploreKeyPoints);
      (data.key_points || []).forEach((pt) => {
        const li = document.createElement("li");
        li.textContent = pt;
        els.exploreKeyPoints.appendChild(li);
      });

      clearChildren(els.exploreSections);
      (data.related_sections || []).forEach((sec) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "section-jump";
        btn.textContent = `View: ${sec.label}`;
        btn.addEventListener("click", () => switchTab(sec.tab));
        els.exploreSections.appendChild(btn);
      });

      els.exploreResult.hidden = false;
    } catch (err) {
      showAlert(err.message);
    } finally {
      els.exploreSubmitBtn.disabled = false;
      els.exploreSubmitBtn.textContent = "Explore";
    }
  }

  async function runFocusAnalysis() {
    if (!state.plan) return;
    hideAlert();
    els.refreshFocusBtn.disabled = true;
    els.refreshFocusBtn.textContent = "Analyzing...";
    try {
      const res = await apiJson(
        `/api/plans/${encodeURIComponent(state.plan.slug)}/focus`,
        { method: "POST" }
      );
      const data = res.result;
      els.focusSummary.textContent = data.summary;

      clearChildren(els.focusSteps);
      (data.priority_next_steps || []).forEach((step) => {
        const card = document.createElement("div");
        card.className = "focus-step";

        const left = document.createElement("div");
        const title = document.createElement("div");
        title.className = "focus-step-title";
        title.textContent = step.title;
        const reason = document.createElement("div");
        reason.className = "focus-step-reason";
        reason.textContent = step.reason;
        left.append(title, reason);

        const jumpBtn = document.createElement("button");
        jumpBtn.type = "button";
        jumpBtn.className = "btn btn-secondary btn-sm";
        jumpBtn.textContent = "Open";
        jumpBtn.addEventListener("click", () => switchTab(step.target_tab));

        card.append(left, jumpBtn);
        els.focusSteps.appendChild(card);
      });

      if (data.suggested_project_focus) {
        els.focusProjectNote.textContent = data.suggested_project_focus;
        els.focusProjectNote.hidden = false;
      } else {
        els.focusProjectNote.hidden = true;
      }

      els.focusPlaceholder.hidden = true;
      els.focusPanel.hidden = false;
    } catch (err) {
      showAlert(err.message);
    } finally {
      els.refreshFocusBtn.disabled = false;
      els.refreshFocusBtn.textContent = "Analyze Next Steps";
    }
  }

  function openModal() {
    els.modalError.hidden = true;
    els.generationStatus.hidden = true;
    els.submitPlanBtn.disabled = false;
    els.newPlanModal.hidden = false;
  }

  function closeModal() {
    if (state.pollTimer) {
      clearInterval(state.pollTimer);
      state.pollTimer = null;
    }
    els.newPlanModal.hidden = true;
  }

  async function handleNewPlanSubmit(event) {
    event.preventDefault();
    els.modalError.hidden = true;

    const formData = new FormData(els.newPlanForm);
    const payload = {
      name: String(formData.get("name") || "").trim(),
      education: String(formData.get("education") || "").trim(),
      current_skills: String(formData.get("current_skills") || "").trim(),
      target_domain: String(formData.get("target_domain") || "").trim(),
    };

    els.submitPlanBtn.disabled = true;
    els.generationStatus.hidden = false;
    els.genStageLabel.textContent = "Starting career assessment...";

    try {
      const res = await apiJson("/api/plans/generate", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      const jobId = res.job.job_id;

      state.pollTimer = setInterval(async () => {
        try {
          const poll = await apiJson(`/api/jobs/${encodeURIComponent(jobId)}`);
          const job = poll.job;
          els.genStageLabel.textContent = job.stage_label || "Building plan...";

          if (job.status === "completed") {
            clearInterval(state.pollTimer);
            state.pollTimer = null;
            closeModal();
            els.newPlanForm.reset();
            await refreshPlanList(job.slug);
          } else if (job.status === "failed") {
            clearInterval(state.pollTimer);
            state.pollTimer = null;
            els.generationStatus.hidden = true;
            els.submitPlanBtn.disabled = false;
            els.modalError.textContent =
              job.error || "We couldn't build the plan right now. Please try again.";
            els.modalError.hidden = false;
          }
        } catch (pollErr) {
          clearInterval(state.pollTimer);
          state.pollTimer = null;
          els.generationStatus.hidden = true;
          els.submitPlanBtn.disabled = false;
          els.modalError.textContent = pollErr.message;
          els.modalError.hidden = false;
        }
      }, 1500);
    } catch (err) {
      els.generationStatus.hidden = true;
      els.submitPlanBtn.disabled = false;
      els.modalError.textContent = err.message;
      els.modalError.hidden = false;
    }
  }

  // Event listeners
  els.globalAlertClose.addEventListener("click", hideAlert);
  els.planSelect.addEventListener("change", () => {
    if (els.planSelect.value) {
      loadPlanBySlug(els.planSelect.value);
    }
  });

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  els.exploreForm.addEventListener("submit", (e) => {
    e.preventDefault();
    runExploreQuery(els.exploreInput.value);
  });

  document.querySelectorAll(".quick-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const q = chip.dataset.query || "";
      els.exploreInput.value = q;
      runExploreQuery(q);
    });
  });

  els.exploreClearBtn.addEventListener("click", () => {
    els.exploreResult.hidden = true;
    els.exploreInput.value = "";
  });

  els.refreshFocusBtn.addEventListener("click", runFocusAnalysis);

  els.newPlanBtn.addEventListener("click", openModal);
  els.emptyNewPlanBtn.addEventListener("click", openModal);
  els.closeModalBtn.addEventListener("click", closeModal);
  els.cancelModalBtn.addEventListener("click", closeModal);
  els.newPlanForm.addEventListener("submit", handleNewPlanSubmit);

  // Initialize
  refreshPlanList();
})();
