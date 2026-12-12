const roles = ["Software Engineer", "Finance Analyst", "Contractor"];
const titles = {
  pending_review: "Pending HR review", approved: "Approved", rejected: "Rejected",
  draft_created: "Cited draft created", issues_flagged: "Policy issues flagged",
  hr_approved: "Approved by HR", hr_rejected: "Rejected by HR",
  email_sent: "Checklist sent to demo inbox", email_delivery_failed: "Email delivery failed",
  item_completed: "Task completed", item_reopened: "Task reopened",
};
const byId = (id) => document.getElementById(id);
const intake = byId("intake-form");
const lookup = byId("lookup-form");
const questions = byId("question-form");
let lastIntake = null;
let statusRequest = 0;

function element(tag, value = "", className = "") {
  const output = document.createElement(tag);
  output.textContent = value;
  output.className = className;
  return output;
}

async function request(route, body, key) {
  const options = { cache: "no-store" };
  if (body) {
    options.method = "POST";
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
    if (key) options.headers["X-HR-Key"] = key;
  }
  const response = await fetch("/api/" + route, options);
  const result = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(result.detail)
      ? result.detail.map((item) => item.loc.at(-1) + ": " + item.msg).join(". ")
      : result.detail || result.message;
    throw new Error(detail || "The workflow could not complete this request.");
  }
  return result;
}

function showView() {
  const [requested, id] = location.hash.slice(1).split("/");
  const view = ["intake", "checklist", "questions"].includes(requested) ? requested : "intake";
  document.querySelectorAll(".view").forEach((section) => { section.hidden = section.id !== view; });
  document.querySelectorAll("[data-nav]").forEach((link) => {
    if (link.dataset.nav === view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (view === "checklist" && id && byId("case").dataset.caseId !== id) {
    lookup.elements.id.value = id;
    loadCase(id);
  }
}

async function handle(form, notice, work) {
  notice.textContent = "";
  const buttons = [...form.querySelectorAll("button")].filter((button) => !button.disabled);
  buttons.forEach((button) => { button.disabled = true; });
  try {
    await work();
  } catch (error) {
    notice.textContent = error.message;
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
}

function localDate() {
  const today = new Date();
  const offset = today.getTimezoneOffset() * 60_000;
  return new Date(today - offset).toISOString().slice(0, 10);
}

document.querySelectorAll("select[name=role]").forEach((select) => {
  roles.forEach((role) => select.append(new Option(role, role)));
});
intake.elements.start_date.value = localDate();
byId("sample").addEventListener("click", () => {
  intake.elements.name.value = "Maya Shah";
  intake.elements.email.value = "maya.shah@northstar.example";
  intake.elements.role.value = "Software Engineer";
  intake.elements.start_date.value = localDate();
});

intake.addEventListener("submit", (event) => {
  event.preventDefault();
  const body = Object.fromEntries(new FormData(intake));
  const fingerprint = JSON.stringify(body);
  if (lastIntake?.fingerprint !== fingerprint) lastIntake = { fingerprint, id: crypto.randomUUID() };
  handle(intake, byId("intake-notice"), async () => {
    const record = await request("intake", { id: lastIntake.id, ...body });
    lastIntake = null;
    openCase(record);
  });
});

function openCase(record) {
  statusRequest++;
  renderCase(record);
  lookup.elements.id.value = record.id;
  byId("lookup-notice").textContent = "";
  location.hash = "checklist/" + record.id;
}

async function loadCase(id) {
  const current = ++statusRequest;
  if (byId("case").dataset.caseId !== id) {
    byId("case").replaceChildren();
    delete byId("case").dataset.caseId;
  }
  await handle(lookup, byId("lookup-notice"), async () => {
    const record = await request("status?id=" + encodeURIComponent(id));
    if (current === statusRequest) openCase(record);
  });
}

lookup.addEventListener("submit", (event) => {
  event.preventDefault();
  loadCase(lookup.elements.id.value.trim());
});

function sources(items) {
  const wrapper = element("div", "", "sources");
  for (const item of items) {
    const link = element("a", item.citation + " · " + item.section);
    link.href = "/" + item.document;
    link.target = "_blank";
    link.rel = "noopener";
    link.title = item.instruction;
    wrapper.append(link);
  }
  return wrapper;
}

function renderCase(record) {
  const output = byId("case");
  output.dataset.caseId = record.id;
  const heading = element("div", "", "panel case-header");
  const summary = element("div");
  summary.append(element("h2", record.name), element("p", record.role + " · Starts " + record.start_date, "muted"));
  heading.append(summary, element("span", titles[record.status], "badge " + record.status));

  const layout = element("div", "", "case-grid");
  const primary = element("div", "", "stack");
  const sidebar = element("div", "", "stack");

  if (record.issues.length) {
    const issues = element("div", "", "panel");
    issues.append(element("h2", "Issues requiring HR review"));
    for (const issue of record.issues) {
      const card = element("article", "", "issue");
      const conflict = issue.type === "conflict";
      card.append(element("h3", (conflict ? "Conflict · " : "Missing policy · ") + issue.label));
      if (conflict) {
        for (const source of issue.sources) {
          card.append(element("p", source.citation + " — " + source.instruction));
        }
        card.append(sources(issue.sources));
      } else {
        card.append(element("p", "The sample documents have no applicable instruction for this requirement."));
      }
      issues.append(card);
    }
    primary.append(issues);
  }

  const checklist = element("div", "", "panel");
  checklist.append(element("h2", "Role checklist"));
  const completed = new Set(record.completed_topics || []);
  if (record.status === "approved") {
    const progress = element("progress");
    progress.max = record.checklist.length;
    progress.value = completed.size;
    progress.setAttribute("aria-label", "Completed onboarding tasks");
    checklist.append(element("p", completed.size + " of " + record.checklist.length + " completed", "progress-text"), progress);
  }
  const progressNotice = element("p", "", "notice");
  progressNotice.setAttribute("aria-live", "polite");
  checklist.append(progressNotice);
  for (const item of record.checklist) {
    const row = element("article", "", "item");
    const title = element("h3", "", "item-heading");
    if (record.status === "approved") {
      const checkbox = element("input");
      checkbox.type = "checkbox";
      checkbox.checked = completed.has(item.topic);
      checkbox.setAttribute("aria-label", "Complete " + item.label);
      checkbox.addEventListener("change", async () => {
        const inputs = [...checklist.querySelectorAll("input")];
        inputs.forEach((input) => { input.disabled = true; });
        progressNotice.textContent = "";
        try {
          const updated = await request("progress", { case_id: record.id, topic: item.topic, complete: checkbox.checked });
          if (output.dataset.caseId === record.id) renderCase(updated);
        } catch (error) {
          checkbox.checked = completed.has(item.topic);
          progressNotice.textContent = error.message;
        } finally {
          inputs.forEach((input) => { input.disabled = false; });
        }
      });
      title.append(checkbox);
    }
    title.append(document.createTextNode(item.label));
    row.append(title, element("p", item.instruction), sources(item.sources));
    checklist.append(row);
  }
  primary.append(checklist);

  const review = element("div", "", "panel");
  review.append(element("h2", "HR decision"));
  if (record.decision) {
    review.append(element("p", record.decision.reviewer + " · " + titles[record.status]),
      element("p", record.decision.note, "muted"));
  }
  if (record.status === "approved") {
    const descriptions = { sent: "Email received by demo inbox.", pending: "Email delivery pending.", failed: "Email delivery failed. HR can retry." };
    review.append(element("p", descriptions[record.email_status], "muted"));
  }
  if (record.status === "pending_review" || (record.status === "approved" && record.email_status !== "sent")) {
    const form = byId("review-template").content.firstElementChild.cloneNode(true);
    const approve = form.querySelector("[value=approve]");
    const reject = form.querySelector("[value=reject]");
    if (record.issues.length) {
      review.append(element("p", "Address flagged issues before approval. You can reject this draft.", "muted"));
      approve.disabled = true;
    }
    if (record.decision) {
      for (const key of ["reviewer", "note"]) {
        form.elements[key].value = record.decision[key];
        form.elements[key].readOnly = true;
      }
      reject.hidden = true;
      approve.textContent = "Retry email";
    }
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const { reviewer, note, hr_key } = Object.fromEntries(new FormData(form));
      const decision = event.submitter?.value;
      if (!decision || (decision === "approve" && approve.disabled)) return;
      handle(form, form.querySelector(".notice"), async () => {
        const updated = await request("decision", { case_id: record.id, reviewer, note, decision }, hr_key);
        if (output.dataset.caseId === record.id) renderCase(updated);
      });
    });
    review.append(form);
  }
  sidebar.append(review);

  const activity = element("div", "", "panel");
  const timeline = element("ol", "", "activity");
  for (const entry of [...record.timeline].reverse()) {
    const line = element("li", titles[entry.event] || entry.event);
    if (entry.topic) line.append(document.createTextNode(" · " + entry.topic));
    line.append(element("small", new Date(entry.at).toLocaleString()));
    timeline.append(line);
  }
  activity.append(element("h2", "Activity"), timeline);
  sidebar.append(activity);

  const trace = element("details", "", "panel");
  trace.append(element("summary", "Agent collaboration"));
  const collaboration = record.collaboration;
  trace.append(element("p", collaboration.coordinator + " → " + collaboration.hr.agent + " · " + collaboration.hr.citations.join(", ")),
    element("p", collaboration.coordinator + " → IT Specialist via A2A " + collaboration.it.card.protocolVersion));
  trace.append(element("pre", JSON.stringify({ request: collaboration.it.request, response: collaboration.it.response }, null, 2)));
  primary.append(trace);
  layout.append(primary, sidebar);
  output.replaceChildren(heading, layout);
}

questions.addEventListener("submit", (event) => {
  event.preventDefault();
  const output = byId("answer");
  output.replaceChildren();
  const data = Object.fromEntries(new FormData(questions));
  handle(questions, byId("question-notice"), async () => {
    const response = await request("questions", data);
    const heading = { answered: "Policy answer", conflict: "Conflicting guidance", missing: "Policy not found" };
    output.append(element("h2", heading[response.status]), element("p", response.answer, "answer-copy"));
    if (response.status === "conflict") {
      response.sources.forEach((source) => output.append(element("p", source.citation + " — " + source.instruction)));
    }
    if (response.sources.length) output.append(sources(response.sources));
  });
});

window.addEventListener("hashchange", showView);
showView();
