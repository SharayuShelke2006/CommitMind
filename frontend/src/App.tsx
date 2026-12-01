import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";

const API_BASE =
  import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000/api";

type Status = "pending" | "completed" | "overdue" | "cancelled" | "updated";
type StatusTab = "all" | "pending" | "completed" | "overdue";
type View = "dashboard" | "all" | "pinned" | "completed" | "analytics";
type IconName =
  | "dashboard" | "list" | "pin" | "check" | "chart" | "settings"
  | "search" | "bell" | "down" | "plus" | "upload" | "calendar"
  | "clock" | "trash" | "more" | "eye" | "close" | "sparkles"
  | "filter" | "arrow" | "menu";

interface Commitment {
  id: number;
  task: string;
  person: string;
  deadline: string | null;
  status: Status;
  commitment_type: string | null;
  evidence: string | null;
  created_at: string;
  confidence: number;
  context_required: boolean;
  source: string;
  model: string | null;
  updated_at: string | null;
  is_pinned: boolean;
  completed_at: string | null;
}

interface HistoryEntry {
  id: number;
  old_status: string | null;
  new_status: string | null;
  old_deadline: string | null;
  new_deadline: string | null;
  reason: string | null;
  changed_at: string;
}

interface Statistics {
  total: number;
  pending: number;
  completed: number;
  overdue: number;
  cancelled: number;
  updated: number;
  tentative: number;
}

interface WeeklyDay {
  date: string;
  pending: number;
  completed: number;
}

interface Analytics {
  recent_extracted_count: number;
  weekly_progress: WeeklyDay[];
}

interface Evaluation {
  baseline?: {
    metrics?: {
      accuracy?: number;
      f1?: number;
    };
  };
  openrouter?: {
    models?: string[];
    metrics?: {
      accuracy?: number;
      f1?: number;
    };
  };
}

interface ProcessResult {
  message_count: number;
  use_ai: boolean;
  extracted_count: number;
  commitments: Commitment[];
}

const iconContent: Record<IconName, ReactNode> = {
  dashboard: <><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" /></>,
  list: <><path d="M8 6h13M8 12h13M8 18h13" /><circle cx="4" cy="6" r="1" /><circle cx="4" cy="12" r="1" /><circle cx="4" cy="18" r="1" /></>,
  pin: <><path d="m16 3 5 5-4 1-4 4-1 5-2-2-4 4-1-1 4-4-2-2 5-1 4-4z" /><path d="m5 21 5-5" /></>,
  check: <><path d="m5 12 4 4L19 6" /><circle cx="12" cy="12" r="9" /></>,
  chart: <><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></>,
  settings: <><circle cx="12" cy="12" r="3" /><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.6a8 8 0 0 1-1.7 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.7-1l-1.7.6-1.4-2.4 1.4-1.1a7 7 0 0 1 0-2l-1.4-1.1 1.4-2.4 1.7.6a8 8 0 0 1 1.7-1l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.7 1l1.7-.6 1.4 2.4-1.4 1.1a7 7 0 0 1 0 2Z" /></>,
  search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 5 5" /></>,
  bell: <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" /><path d="M10 21h4" /></>,
  down: <path d="m7 10 5 5 5-5" />,
  plus: <><path d="M12 5v14M5 12h14" /></>,
  upload: <><path d="M12 16V4m-5 5 5-5 5 5" /><path d="M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5" /></>,
  calendar: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 10h18" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  trash: <><path d="M4 7h16M10 11v6M14 11v6M5 7l1 14h12l1-14M9 7V4h6v3" /></>,
  more: <><circle cx="5" cy="12" r="1" /><circle cx="12" cy="12" r="1" /><circle cx="19" cy="12" r="1" /></>,
  eye: <><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Z" /><circle cx="12" cy="12" r="2.5" /></>,
  close: <><path d="m6 6 12 12M18 6 6 18" /></>,
  sparkles: <><path d="m12 3 1.5 5.5L19 10l-5.5 1.5L12 17l-1.5-5.5L5 10l5.5-1.5L12 3Z" /><path d="m19 16 .8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z" /></>,
  filter: <><path d="M4 5h16l-6 7v6l-4 2v-8z" /></>,
  arrow: <><path d="M5 12h14M13 6l6 6-6 6" /></>,
  menu: <><path d="M4 6h16M4 12h16M4 18h16" /></>,
};

function Icon({
  name,
  size = 18,
  className,
}: {
  name: IconName;
  size?: number;
  className?: string;
}) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {iconContent[name]}
    </svg>
  );
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  if (response.status === 204) return undefined as T;
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as
      | { detail?: string }
      | null;
    throw new Error(body?.detail ?? `Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

function uploadChat(
  file: File,
  useAi: boolean,
  onProgress: (progress: number | null) => void,
): Promise<ProcessResult> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    const params = new URLSearchParams({ use_ai: String(useAi) });
    request.open("POST", `${API_BASE}/upload?${params.toString()}`);
    request.timeout = 90_000;
    request.upload.onprogress = (event) => {
      onProgress(
        event.lengthComputable
          ? Math.round((event.loaded / event.total) * 100)
          : null,
      );
    };
    request.upload.onload = () => onProgress(null);
    request.onload = () => {
      let payload: ProcessResult | { detail?: string };
      try {
        payload = JSON.parse(request.responseText) as
          | ProcessResult
          | { detail?: string };
      } catch {
        reject(new Error("The server returned an unreadable response."));
        return;
      }
      if (request.status < 200 || request.status >= 300) {
        reject(
          new Error(
            "detail" in payload && payload.detail
              ? payload.detail
              : `Upload failed (${request.status})`,
          ),
        );
        return;
      }
      resolve(payload as ProcessResult);
    };
    request.onerror = () => reject(new Error("Could not reach the CommitMind API."));
    request.ontimeout = () =>
      reject(new Error("The upload took too long. Check the API and try again."));
    request.onabort = () => reject(new Error("The upload was cancelled."));
    const form = new FormData();
    form.append("file", file);
    request.send(form);
  });
}

function formatStatus(status: string) {
  return status.replaceAll("_", " ");
}

function formatDate(value: string | null | undefined) {
  if (!value) return "No deadline";
  return value;
}

function App() {
  const [commitments, setCommitments] = useState<Commitment[]>([]);
  const [pinned, setPinned] = useState<Commitment[]>([]);
  const [completed, setCompleted] = useState<Commitment[]>([]);
  const [statistics, setStatistics] = useState<Statistics | null>(null);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [people, setPeople] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const [personFilter, setPersonFilter] = useState("");
  const [deadlineFilter, setDeadlineFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [activeTab, setActiveTab] = useState<StatusTab>("all");
  const [activeView, setActiveView] = useState<View>("dashboard");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [useAi, setUseAi] = useState(false);
  const [chatText, setChatText] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [processing, setProcessing] = useState(false);
  const [processingLabel, setProcessingLabel] = useState("");
  const [processedSummary, setProcessedSummary] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [apiOnline, setApiOnline] = useState(false);
  const [actionId, setActionId] = useState<number | null>(null);
  const [openMenuId, setOpenMenuId] = useState<number | null>(null);
  const [selectedCommitment, setSelectedCommitment] =
    useState<Commitment | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [deadlineDraft, setDeadlineDraft] = useState("");
  const [statusDraft, setStatusDraft] = useState<Status>("pending");
  const [showSettings, setShowSettings] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [showHeaderProfile, setShowHeaderProfile] = useState(false);
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  const [evaluateWithLlm, setEvaluateWithLlm] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const searchInput = useRef<HTMLInputElement>(null);

  const refresh = useCallback(async (showLoader = false) => {
    if (showLoader) setLoading(true);
    try {
      const [rows, pinnedRows, completedRows, stats, insights, peopleList] =
        await Promise.all([
          api<Commitment[]>("/commitments?limit=500"),
          api<Commitment[]>("/commitments/pinned"),
          api<Commitment[]>("/commitments/completed"),
          api<Statistics>("/statistics"),
          api<Analytics>("/analytics"),
          api<string[]>("/people"),
        ]);
      setCommitments(rows);
      setPinned(pinnedRows);
      setCompleted(completedRows);
      setStatistics(stats);
      setAnalytics(insights);
      setPeople(peopleList);
      setApiOnline(true);
      setError("");
    } catch (reason) {
      setApiOnline(false);
      setError(
        reason instanceof Error ? reason.message : "Could not load CommitMind.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh(true);
  }, [refresh]);

  useEffect(() => {
    function focusSearch(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchInput.current?.focus();
      }
    }
    window.addEventListener("keydown", focusSearch);
    return () => window.removeEventListener("keydown", focusSearch);
  }, []);

  const filteredCommitments = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();
    return commitments.filter((item) => {
      if (activeView === "pinned" && !item.is_pinned) return false;
      if (
        (activeView === "completed" ||
          (activeView !== "pinned" && activeTab === "completed")) &&
        item.status !== "completed"
      ) return false;
      if (
        activeView !== "completed" &&
        activeView !== "pinned" &&
        activeTab === "pending" &&
        item.status !== "pending"
      ) return false;
      if (
        activeView !== "completed" &&
        activeView !== "pinned" &&
        activeTab === "overdue" &&
        item.status !== "overdue"
      ) return false;
      if (statusFilter && item.status !== statusFilter) return false;
      if (personFilter && item.person.toLocaleLowerCase() !== personFilter.toLocaleLowerCase()) {
        return false;
      }
      if (deadlineFilter === "with" && !item.deadline?.trim()) return false;
      if (deadlineFilter === "without" && item.deadline?.trim()) return false;
      if (
        query &&
        !`${item.task} ${item.person} ${item.deadline ?? ""} ${item.evidence ?? ""}`
          .toLocaleLowerCase()
          .includes(query)
      ) return false;
      return true;
    });
  }, [
    activeTab,
    activeView,
    commitments,
    deadlineFilter,
    personFilter,
    search,
    statusFilter,
  ]);

  const recentCompleted = useMemo(
    () => completed.slice(0, 4),
    [completed],
  );
  const confidenceSummary = useMemo(() => {
    const buckets = [
      { label: "High confidence", lower: 0.7 },
      { label: "Medium confidence", lower: 0.4 },
      { label: "Needs review", lower: 0 },
    ];
    return buckets.map((bucket, index) => {
      const upper = buckets[index - 1]?.lower ?? 1.01;
      const count = commitments.filter(
        (item) => item.confidence >= bucket.lower && item.confidence < upper,
      ).length;
      return { ...bucket, count };
    });
  }, [commitments]);

  function chooseView(view: View) {
    setActiveView(view);
    setStatusFilter("");
    setOpenMenuId(null);
    if (view === "all" || view === "dashboard") setActiveTab("all");
    if (view === "analytics") {
      window.setTimeout(
        () => document.getElementById("analytics")?.scrollIntoView({ behavior: "smooth" }),
        0,
      );
    } else if (view === "all" || view === "pinned" || view === "completed") {
      window.setTimeout(
        () => document.getElementById("commitments")?.scrollIntoView({ behavior: "smooth" }),
        0,
      );
    } else {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  function showResult(result: ProcessResult) {
    setProcessedSummary(
      `${result.message_count} messages · ${result.extracted_count} commitments extracted`,
    );
    setNotice(
      result.use_ai
        ? `Conversation processed. ${result.extracted_count} commitments extracted.`
        : "Conversation processed. Turn on OpenRouter AI to extract new commitments.",
    );
  }

  async function processText() {
    if (!chatText.trim()) {
      setError("Paste a WhatsApp conversation first.");
      return;
    }
    setProcessing(true);
    setProcessingLabel("Processing conversation…");
    setError("");
    setNotice("");
    setProcessedSummary("");
    setSelectedFile(null);
    if (fileInput.current) fileInput.current.value = "";
    try {
      const result = await api<ProcessResult>("/process", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chat_text: chatText, use_ai: useAi }),
      });
      showResult(result);
      setChatText("");
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Processing failed.");
    } finally {
      setProcessing(false);
      setProcessingLabel("");
    }
  }

  async function processFile(file: File | null) {
    if (!file) return;
    setSelectedFile(file);
    setProcessing(true);
    setProcessingLabel("Uploading and processing…");
    setUploadProgress(0);
    setError("");
    setNotice("");
    setProcessedSummary("");
    try {
      const result = await uploadChat(file, useAi, setUploadProgress);
      showResult(result);
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Upload failed.");
    } finally {
      setProcessing(false);
      setProcessingLabel("");
      setUploadProgress(null);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  async function updateStatus(item: Commitment, status: Status) {
    setActionId(item.id);
    setError("");
    setNotice("");
    try {
      await api<Commitment>(`/commitments/${item.id}/status`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          status,
          reason: status === "completed" ? "Completed from dashboard" : "Updated from dashboard",
        }),
      });
      setNotice(status === "completed" ? "Commitment marked complete." : "Commitment status updated.");
      await refresh();
      if (selectedCommitment?.id === item.id) {
        setSelectedCommitment((current) => current ? { ...current, status } : current);
        setHistory(
          await api<HistoryEntry[]>(`/commitments/${item.id}/history`),
        );
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update status.");
    } finally {
      setActionId(null);
    }
  }

  async function togglePin(item: Commitment) {
    setActionId(item.id);
    setOpenMenuId(null);
    setError("");
    try {
      await api<Commitment>(`/commitments/${item.id}/pin`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_pinned: !item.is_pinned }),
      });
      setSelectedCommitment((current) =>
        current?.id === item.id
          ? { ...current, is_pinned: !item.is_pinned }
          : current,
      );
      setNotice(item.is_pinned ? "Commitment unpinned." : "Commitment pinned.");
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update pin.");
    } finally {
      setActionId(null);
    }
  }

  async function deleteItem(item: Commitment) {
    setOpenMenuId(null);
    const confirmed = window.confirm(
      `Delete “${item.task}” for ${item.person}? This also removes its history and cannot be undone.`,
    );
    if (!confirmed) return;
    setActionId(item.id);
    setError("");
    try {
      await api<void>(`/commitments/${item.id}`, { method: "DELETE" });
      setNotice("Commitment and its history were deleted.");
      if (selectedCommitment?.id === item.id) setSelectedCommitment(null);
      await refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not delete commitment.");
    } finally {
      setActionId(null);
    }
  }

  async function openDetails(item: Commitment) {
    setSelectedCommitment(item);
    setDeadlineDraft(item.deadline ?? "");
    setStatusDraft(item.status);
    setHistory([]);
    setDetailsLoading(true);
    setOpenMenuId(null);
    setError("");
    try {
      const entries = await api<HistoryEntry[]>(
        `/commitments/${item.id}/history`,
      );
      setHistory(entries);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load history.");
    } finally {
      setDetailsLoading(false);
    }
  }

  async function saveDeadline() {
    if (!selectedCommitment) return;
    setActionId(selectedCommitment.id);
    setError("");
    try {
      const updated = await api<Commitment>(
        `/commitments/${selectedCommitment.id}/deadline`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            deadline: deadlineDraft.trim() || null,
            reason: "Deadline updated from dashboard",
          }),
        },
      );
      setSelectedCommitment(updated);
      setNotice("Deadline saved to commitment history.");
      await refresh();
      setHistory(
        await api<HistoryEntry[]>(
          `/commitments/${selectedCommitment.id}/history`,
        ),
      );
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save deadline.");
    } finally {
      setActionId(null);
    }
  }

  async function runEvaluation() {
    setError("");
    setNotice("");
    setProcessing(true);
    setProcessingLabel("Running held-out evaluation…");
    try {
      const result = await api<Evaluation>("/evaluation", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ with_llm: evaluateWithLlm }),
      });
      setEvaluation(result);
      setNotice("Evaluation completed.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Evaluation failed.");
    } finally {
      setProcessing(false);
      setProcessingLabel("");
    }
  }

  const cards = [
    { label: "Total commitments", value: statistics?.total ?? 0, icon: "list" as const, tone: "purple" },
    { label: "Pending", value: statistics?.pending ?? 0, icon: "clock" as const, tone: "amber" },
    { label: "Completed", value: statistics?.completed ?? 0, icon: "check" as const, tone: "green" },
    { label: "Overdue", value: statistics?.overdue ?? 0, icon: "calendar" as const, tone: "red" },
  ];

  const viewTitle = activeView === "pinned"
    ? "Pinned commitments"
    : activeView === "completed"
      ? "Completed commitments"
      : activeView === "all"
        ? "All commitments"
        : "Your commitments";

  return (
    <div className={`dashboard-shell ${sidebarCollapsed ? "sidebar-is-collapsed" : ""}`}>
      <aside className="sidebar">
        <button className="brand" onClick={() => chooseView("dashboard")} aria-label="CommitMind dashboard">
          <span className="brand-mark"><Icon name="sparkles" size={22} /></span>
          <span className="brand-name">Commit<span>Mind</span></span>
        </button>
        <span className="nav-caption">WORKSPACE</span>
        <nav className="side-nav" aria-label="Main navigation">
          <button aria-label="Dashboard" className={`side-link ${activeView === "dashboard" ? "active" : ""}`} onClick={() => chooseView("dashboard")}><Icon name="dashboard" /><span className="nav-label">Dashboard</span></button>
          <button aria-label="All commitments" className={`side-link ${activeView === "all" ? "active" : ""}`} onClick={() => chooseView("all")}><Icon name="list" /><span className="nav-label">All commitments</span><span className="nav-count">{statistics?.total ?? 0}</span></button>
          <button aria-label="Pinned" className={`side-link ${activeView === "pinned" ? "active" : ""}`} onClick={() => chooseView("pinned")}><Icon name="pin" /><span className="nav-label">Pinned</span><span className="nav-count">{pinned.length}</span></button>
          <button aria-label="Completed" className={`side-link ${activeView === "completed" ? "active" : ""}`} onClick={() => chooseView("completed")}><Icon name="check" /><span className="nav-label">Completed</span><span className="nav-count">{statistics?.completed ?? 0}</span></button>
          <button aria-label="Analytics" className={`side-link ${activeView === "analytics" ? "active" : ""}`} onClick={() => chooseView("analytics")}><Icon name="chart" /><span className="nav-label">Analytics</span></button>
          <button aria-label="Settings" className="side-link" onClick={() => setShowSettings(true)}><Icon name="settings" /><span className="nav-label">Settings</span></button>
        </nav>
        <div className="sidebar-spacer" />
        <div className="sidebar-promo">
          <span className="promo-icon"><Icon name="sparkles" size={20} /></span>
          <strong>AI-powered memory</strong>
          <p>Keep promises visible and follow through with confidence.</p>
        </div>
        <div className="sidebar-profile">
          <span className="avatar">S</span>
          <span className="profile-copy"><strong>Sharayu</strong><small>Personal workspace</small></span>
          <button className="icon-button profile-trigger" aria-label="Open profile menu" onClick={() => setShowProfile((value) => !value)}><Icon name="down" size={15} /></button>
          {showProfile && <div className="profile-menu"><button onClick={() => { setShowProfile(false); setShowSettings(true); }}><Icon name="settings" size={15} /> Settings</button><span>Local workspace</span></div>}
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <button className="tablet-sidebar-toggle icon-button" aria-label="Toggle sidebar" aria-expanded={!sidebarCollapsed} onClick={() => setSidebarCollapsed((value) => !value)}><Icon name="menu" size={18} /></button>
          <div className="mobile-brand"><span className="brand-mark"><Icon name="sparkles" size={19} /></span>CommitMind</div>
          <div className="topbar-search">
            <Icon name="search" size={17} />
            <input
              ref={searchInput}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search commitments…"
              aria-label="Search commitments"
            />
            <kbd>Ctrl K</kbd>
          </div>
          <div className="topbar-actions">
            <span className={`api-status ${apiOnline ? "online" : "offline"}`}><i />{apiOnline ? "Connected" : "API offline"}</span>
            <div className="popover-anchor">
              <button className="icon-button notification-button" aria-label="Notifications" onClick={() => setShowNotifications((value) => !value)}>
                <Icon name="bell" size={18} />
                {(statistics?.overdue ?? 0) > 0 && <span className="notification-badge">{statistics?.overdue}</span>}
              </button>
              {showNotifications && <div className="popover notification-popover"><strong>Commitment alerts</strong><p>{statistics?.overdue ? `${statistics.overdue} overdue commitment${statistics.overdue === 1 ? "" : "s"} need attention.` : "You’re all caught up. No overdue commitments."}</p><button onClick={() => { setShowNotifications(false); chooseView("all"); setStatusFilter("overdue"); }}>Review overdue <Icon name="arrow" size={14} /></button></div>}
            </div>
            <div className="popover-anchor">
              <button className="top-profile" onClick={() => setShowHeaderProfile((value) => !value)} aria-label="Open profile settings" aria-expanded={showHeaderProfile}><span className="avatar">S</span><Icon name="down" size={14} /></button>
              {showHeaderProfile && <div className="popover profile-popover"><strong>Sharayu</strong><p>Personal workspace</p><button onClick={() => { setShowHeaderProfile(false); setShowSettings(true); }}><Icon name="settings" size={14} /> Settings</button></div>}
            </div>
          </div>
        </header>

        <nav className="mobile-nav" aria-label="Mobile navigation">
          {(["dashboard", "all", "pinned", "completed", "analytics"] as View[]).map((view) => (
            <button key={view} className={activeView === view ? "active" : ""} onClick={() => chooseView(view)}>
              <Icon name={view === "all" ? "list" : view === "pinned" ? "pin" : view === "completed" ? "check" : view === "analytics" ? "chart" : "dashboard"} size={17} />
              <span>{view === "all" ? "All" : view[0].toUpperCase() + view.slice(1)}</span>
            </button>
          ))}
          <button onClick={() => setShowSettings(true)}><Icon name="settings" size={17} /><span>Settings</span></button>
        </nav>

        <main className="main-content">
          <section className="welcome-row">
            <div>
              <p className="eyebrow">YOUR COMMITMENT MEMORY</p>
              <h1>Good morning, Sharayu <span aria-hidden="true">👋</span></h1>
              <p className="subtitle">Here’s what’s happening with your commitments.</p>
            </div>
            <button className="button button-outline refresh-button" onClick={() => void refresh(true)} disabled={loading}>
              <span className={loading ? "spin" : ""}>↻</span> Refresh
            </button>
          </section>

          {(error || notice) && (
            <div className={`alert ${error ? "alert-error" : "alert-success"}`} role={error ? "alert" : "status"}>
              <span>{error || notice}</span>
              <button className="icon-button" aria-label="Dismiss message" onClick={() => { setError(""); setNotice(""); }}><Icon name="close" size={15} /></button>
            </div>
          )}

          <section className="stat-grid" aria-label="Commitment statistics">
            {cards.map((card) => (
              <article className="stat-card" key={card.label}>
                <span className={`stat-icon ${card.tone}`}><Icon name={card.icon} size={19} /></span>
                <div className="stat-copy"><span>{card.label}</span><strong>{loading ? "—" : card.value}</strong></div>
                <span className="stat-decoration">{card.label === "Total commitments" ? `${people.length} people tracked` : "From your memory"}</span>
              </article>
            ))}
          </section>

          <div className="dashboard-grid">
            <div className="primary-column">
              <section className="panel import-panel" aria-labelledby="import-title">
                <div className="section-heading">
                  <div><p className="eyebrow">ADD TO YOUR MEMORY</p><h2 id="import-title">Import a conversation</h2></div>
                  <span className={`ai-ready ${useAi ? "enabled" : ""}`}><Icon name="sparkles" size={14} />{useAi ? "AI extraction on" : "AI optional"}</span>
                </div>
                <div className="import-layout">
                  <div className="dropzone" role="button" tabIndex={0} onKeyDown={(event) => { if (!processing && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); fileInput.current?.click(); } }} onClick={(event) => { if (event.target !== fileInput.current && !processing) fileInput.current?.click(); }} onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); void processFile(event.dataTransfer.files[0] ?? null); }}>
                    <input
                      ref={fileInput}
                      type="file"
                      accept=".txt,text/plain"
                      aria-label="Upload WhatsApp text export"
                      onChange={(event) => void processFile(event.target.files?.[0] ?? null)}
                      disabled={processing}
                    />
                    <span className="drop-icon"><Icon name="upload" size={21} /></span>
                    <strong>{selectedFile?.name ?? "Choose WhatsApp export"}</strong>
                    <span>Drop a .txt file here or <u>browse</u></span>
                    <small>UTF-8 text · up to 1 MB</small>
                  </div>
                  <div className="manual-import">
                    <label htmlFor="chat-text">Or paste chat text</label>
                    <textarea
                      id="chat-text"
                      value={chatText}
                      onChange={(event) => setChatText(event.target.value)}
                      placeholder={"30/11/26, 10:30 pm - Alex: I'll share the report tomorrow…"}
                      disabled={processing}
                    />
                    <div className="import-controls">
                      <label className="ai-toggle">
                        <input type="checkbox" checked={useAi} onChange={(event) => setUseAi(event.target.checked)} disabled={processing} />
                        <span className="toggle-track"><i /></span>
                        <span>Use OpenRouter AI</span>
                      </label>
                      <button className="button button-primary" onClick={() => void processText()} disabled={processing || !chatText.trim()}>
                        {processing && processingLabel === "Processing conversation…" ? <span className="spinner" /> : <Icon name="plus" size={16} />}
                        {processing && processingLabel === "Processing conversation…" ? "Working…" : "Process chat"}
                      </button>
                    </div>
                  </div>
                </div>
                {processing && (
                  <div className="processing-status" aria-live="polite">
                    <div className="progress-copy"><span>{processingLabel || "Processing…"}</span><strong>{uploadProgress === null ? "Please wait" : `${uploadProgress}%`}</strong></div>
                    <div className="progress-track"><i className={uploadProgress === null ? "indeterminate" : ""} style={uploadProgress === null ? undefined : { width: `${uploadProgress}%` }} /></div>
                  </div>
                )}
                {selectedFile && !processing && (
                  <div className="file-result"><Icon name="check" size={16} /><span><strong>{selectedFile.name}</strong></span><button className="icon-button" aria-label="Clear selected file" onClick={() => setSelectedFile(null)}><Icon name="close" size={15} /></button></div>
                )}
                {processedSummary && !processing && <p className="import-summary"><Icon name="check" size={15} />{processedSummary}</p>}
                <p className="privacy-note">With AI enabled, chat text is sent to OpenRouter for extraction. With AI off, no new commitments are extracted.</p>
              </section>

              <section className="panel commitments-panel" id="commitments">
                <div className="commitments-heading">
                  <div><p className="eyebrow">PERSISTENT MEMORY</p><h2>{viewTitle}<span className="record-count">{filteredCommitments.length}</span></h2></div>
                  <div className="filter-controls">
                    <label className="filter-select"><Icon name="filter" size={14} /><select value={personFilter} onChange={(event) => setPersonFilter(event.target.value)} aria-label="Filter by person"><option value="">All people</option>{people.map((person) => <option key={person} value={person}>{person}</option>)}</select></label>
                    <label className="filter-select"><Icon name="calendar" size={14} /><select value={deadlineFilter} onChange={(event) => setDeadlineFilter(event.target.value)} aria-label="Filter by deadline"><option value="">Any deadline</option><option value="with">Has deadline</option><option value="without">No deadline</option></select></label>
                    <label className="filter-select status-filter"><select value={statusFilter} onChange={(event) => { setStatusFilter(event.target.value); setActiveTab("all"); }} aria-label="Filter by status"><option value="">Any status</option><option value="pending">Pending</option><option value="completed">Completed</option><option value="overdue">Overdue</option><option value="cancelled">Cancelled</option><option value="updated">Updated</option></select></label>
                  </div>
                </div>
                <div className="table-tabs" role="tablist" aria-label="Commitment status">
                  {(["all", "pending", "completed", "overdue"] as StatusTab[]).map((tab) => (
                    <button
                      key={tab}
                      role="tab"
                      aria-selected={activeTab === tab}
                      className={activeTab === tab ? "active" : ""}
                      onClick={() => { setActiveTab(tab); setActiveView("all"); setStatusFilter(""); }}
                    >
                      {tab[0].toUpperCase() + tab.slice(1)}
                      {tab !== "all" && <span>{statistics?.[tab] ?? 0}</span>}
                    </button>
                  ))}
                </div>
                {loading ? (
                  <div className="table-state"><span className="spinner large" /><strong>Loading commitments…</strong></div>
                ) : filteredCommitments.length === 0 ? (
                  <div className="table-state"><span className="empty-icon"><Icon name="list" size={22} /></span><strong>{commitments.length ? "No commitments match these filters" : "Your commitment memory is ready"}</strong><p>{commitments.length ? "Try clearing a filter or search term." : "Import a WhatsApp conversation to get started."}</p></div>
                ) : (
                  <div className="table-scroll">
                    <table className="commitment-table">
                      <thead><tr><th>Task</th><th>Person</th><th>Deadline</th><th>Status</th><th>Confidence</th><th aria-label="Actions" /></tr></thead>
                      <tbody>
                        {filteredCommitments.map((item) => (
                          <tr key={item.id}>
                            <td>
                              <div className="task-cell">
                                <button
                                  className={`complete-check ${item.status === "completed" ? "checked" : ""}`}
                                  onClick={() => item.status !== "completed" && void updateStatus(item, "completed")}
                                  aria-label={item.status === "completed" ? `${item.task} completed` : `Mark ${item.task} complete`}
                                  disabled={item.status === "completed" || actionId === item.id}
                                >
                                  {item.status === "completed" && <Icon name="check" size={14} />}
                                </button>
                                <button className="task-link" onClick={() => void openDetails(item)}>{item.task}</button>
                                {item.commitment_type === "tentative" && <span className="tentative-tag">Tentative</span>}
                                {item.is_pinned && <span className="pinned-tag"><Icon name="pin" size={12} />Pinned</span>}
                                {item.evidence && <span className="task-evidence">{item.evidence}</span>}
                              </div>
                            </td>
                            <td><span className="person-cell"><span className="person-avatar">{item.person.trim().charAt(0).toUpperCase() || "?"}</span>{item.person}</span></td>
                            <td><span className="deadline-cell"><Icon name="calendar" size={14} />{formatDate(item.deadline)}</span></td>
                            <td><span className={`status-pill ${item.status}`}>{formatStatus(item.status)}</span></td>
                            <td><span className="confidence-chip">{(item.confidence * 100).toFixed(0)}%</span></td>
                            <td>
                              <div className="row-actions">
                                <button className={`icon-button pin-action ${item.is_pinned ? "is-pinned" : ""}`} onClick={() => void togglePin(item)} aria-label={item.is_pinned ? "Unpin commitment" : "Pin commitment"} disabled={actionId === item.id}><Icon name="pin" size={17} /></button>
                                <div className="action-menu-wrap">
                                  <button className="icon-button" aria-label={`More actions for ${item.task}`} aria-expanded={openMenuId === item.id} onClick={() => setOpenMenuId(openMenuId === item.id ? null : item.id)}><Icon name="more" size={18} /></button>
                                  {openMenuId === item.id && <div className="action-menu">
                                    <button onClick={() => void openDetails(item)}><Icon name="eye" size={15} />View details & evidence</button>
                                    <button onClick={() => void openDetails(item)}><Icon name="calendar" size={15} />Edit deadline & history</button>
                                    {item.status !== "completed" && <button onClick={() => { setOpenMenuId(null); void updateStatus(item, "completed"); }}><Icon name="check" size={15} />Mark as complete</button>}
                                    <button onClick={() => void togglePin(item)}><Icon name="pin" size={15} />{item.is_pinned ? "Unpin commitment" : "Pin commitment"}</button>
                                    <button className="danger-action" onClick={() => void deleteItem(item)}><Icon name="trash" size={15} />Delete commitment</button>
                                  </div>}
                                </div>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              {(activeView === "dashboard" || activeView === "all") &&
                activeTab !== "completed" &&
                statusFilter !== "completed" && (
                <section className="panel completed-panel">
                  <div className="section-heading"><div><p className="eyebrow">FOLLOW-THROUGH</p><h2>Completed commitments</h2></div><button className="text-button" onClick={() => chooseView("completed")}>View all ({completed.length}) <Icon name="arrow" size={15} /></button></div>
                  {loading ? <p className="muted-copy">Loading completed commitments…</p> : recentCompleted.length === 0 ? <p className="muted-copy">Completed commitments will appear here.</p> : <div className="completed-list">
                    {recentCompleted.map((item) => <div className="completed-row" key={item.id}>
                      <span className="completed-mark"><Icon name="check" size={15} /></span>
                      <span className="completed-task"><strong>{item.task}</strong><small>{item.person}</small></span>
                      <span className="completed-date">{item.completed_at ? new Date(item.completed_at).toLocaleDateString() : "Completed"}</span>
                      <span className="confidence-chip">{(item.confidence * 100).toFixed(0)}%</span>
                      <button className="icon-button" aria-label={`View ${item.task}`} onClick={() => void openDetails(item)}><Icon name="eye" size={16} /></button>
                    </div>)}
                  </div>}
                </section>
              )}

              <section className="panel evaluation-panel" id="analytics">
                <div className="section-heading"><div><p className="eyebrow">MODEL QUALITY</p><h2>Evaluation & extraction quality</h2></div><span className="soft-icon"><Icon name="chart" size={19} /></span></div>
                <div className="analytics-content">
                  <div className="evaluation-block">
                    <p className="muted-copy">Run the held-out synthetic evaluation to compare measured model performance.</p>
                    {evaluation?.baseline?.metrics ? <div className="evaluation-metrics">
                      <div><span>Rule accuracy</span><strong>{((evaluation.baseline.metrics.accuracy ?? 0) * 100).toFixed(1)}%</strong></div>
                      <div><span>Rule F1</span><strong>{((evaluation.baseline.metrics.f1 ?? 0) * 100).toFixed(1)}%</strong></div>
                      {evaluation.openrouter?.metrics && <>
                        <div><span>OpenRouter accuracy</span><strong>{((evaluation.openrouter.metrics.accuracy ?? 0) * 100).toFixed(1)}%</strong></div>
                        <div><span>OpenRouter F1</span><strong>{((evaluation.openrouter.metrics.f1 ?? 0) * 100).toFixed(1)}%</strong></div>
                        {evaluation.openrouter.models?.map((model) => <small key={model}>{model}</small>)}
                      </>}
                    </div> : <p className="empty-note">No evaluation run in this session.</p>}
                    <label className="evaluation-toggle"><input type="checkbox" checked={evaluateWithLlm} onChange={(event) => setEvaluateWithLlm(event.target.checked)} disabled={processing} />Include real OpenRouter calls (uses quota)</label>
                    <button className="button button-outline" onClick={() => void runEvaluation()} disabled={processing}>{processing ? "Running…" : "Run evaluation"} <Icon name="arrow" size={15} /></button>
                  </div>
                  <div className="confidence-block">
                    <span className="small-label">CONFIDENCE DISTRIBUTION</span>
                    {confidenceSummary.map((bucket) => <div className="confidence-row" key={bucket.label}>
                      <span>{bucket.label}</span><div className="confidence-track"><i style={{ width: `${commitments.length ? (bucket.count / commitments.length) * 100 : 0}%` }} /></div><strong>{bucket.count}</strong>
                    </div>)}
                    <div className="insight-foot"><span>Tentative commitments</span><strong>{statistics?.tentative ?? 0}</strong></div>
                  </div>
                </div>
              </section>
            </div>

            <aside className="right-column">
              <section className="panel widget pinned-widget">
                <div className="widget-heading"><div><span className="widget-icon lavender"><Icon name="pin" size={16} /></span><h2>Pinned commitments</h2></div><button className="icon-button" aria-label="View all pinned commitments" onClick={() => chooseView("pinned")}><Icon name="arrow" size={16} /></button></div>
                {loading ? <p className="muted-copy">Loading pinned items…</p> : pinned.length === 0 ? <div className="widget-empty"><Icon name="pin" size={20} /><span>Pin important commitments to keep them close.</span></div> : <div className="pinned-list">
                  {pinned.slice(0, 4).map((item) => <button className="pinned-item" key={item.id} onClick={() => void openDetails(item)}><span><strong>{item.task}</strong><small>{item.person}</small></span><span className="pinned-deadline">{formatDate(item.deadline)}</span></button>)}
                  {pinned.length > 4 && <button className="widget-link" onClick={() => chooseView("pinned")}>View all {pinned.length} pinned <Icon name="arrow" size={14} /></button>}
                </div>}
              </section>

              <section className="panel widget insights-widget">
                <div className="widget-heading"><div><span className="widget-icon lavender"><Icon name="sparkles" size={17} /></span><h2>AI memory insights</h2></div></div>
                {loading ? <p className="muted-copy">Loading recent activity…</p> : <><strong className="insight-number">{analytics?.recent_extracted_count ?? 0}</strong><p className="insight-copy">AI-extracted commitments saved in the last 7 days.</p><button className="widget-link" onClick={() => chooseView("analytics")}>View analytics <Icon name="arrow" size={14} /></button></>}
              </section>

              <section className="panel widget weekly-widget">
                <div className="widget-heading"><div><span className="widget-icon lavender"><Icon name="chart" size={16} /></span><h2>Weekly progress</h2></div><span className="completion-rate">{statistics?.total ? Math.round(((statistics.completed ?? 0) / statistics.total) * 100) : 0}%</span></div>
                <p className="widget-subtitle">Pending additions and completed actions</p>
                {loading ? <p className="muted-copy">Loading weekly activity…</p> : <div className="weekly-chart" aria-label="Weekly completed and pending commitment activity">
                  {(analytics?.weekly_progress ?? []).map((day) => {
                    const maxValue = Math.max(1, ...((analytics?.weekly_progress ?? []).flatMap((entry) => [entry.pending, entry.completed])));
                    return <div className="week-column" key={day.date} title={`${day.pending} pending added, ${day.completed} completed`}>
                      <div className="week-bars"><i className="pending-bar" style={{ height: `${Math.max(day.pending ? 10 : 2, (day.pending / maxValue) * 46)}px` }} /><i className="completed-bar" style={{ height: `${Math.max(day.completed ? 10 : 2, (day.completed / maxValue) * 46)}px` }} /></div>
                      <span>{new Date(`${day.date}T00:00:00`).toLocaleDateString(undefined, { weekday: "short" })}</span>
                    </div>;
                  })}
                </div>}
                <div className="chart-legend"><span><i className="pending-key" />Pending added</span><span><i className="completed-key" />Completed</span></div>
              </section>
            </aside>
          </div>

          <footer className="footer-note">CommitMind · Private by default · AI processing is opt-in per conversation</footer>
        </main>
      </div>

      {selectedCommitment && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setSelectedCommitment(null); }}>
          <section className="details-modal" role="dialog" aria-modal="true" aria-labelledby="details-title">
            <div className="modal-heading"><div><p className="eyebrow">COMMITMENT DETAILS</p><h2 id="details-title">{selectedCommitment.task}</h2></div><button className="icon-button" aria-label="Close details" onClick={() => setSelectedCommitment(null)}><Icon name="close" /></button></div>
            <div className="detail-meta"><span>{selectedCommitment.person}</span><span className={`status-pill ${selectedCommitment.status}`}>{formatStatus(selectedCommitment.status)}</span><span>{(selectedCommitment.confidence * 100).toFixed(0)}% confidence</span></div>
            <div className="detail-field"><label htmlFor="detail-deadline">Deadline</label><div className="deadline-edit"><input id="detail-deadline" value={deadlineDraft} onChange={(event) => setDeadlineDraft(event.target.value)} placeholder="No deadline" /><button onClick={() => void saveDeadline()} disabled={actionId === selectedCommitment.id}>Save deadline</button></div></div>
            <div className="detail-field"><label htmlFor="detail-status">Status</label><div className="deadline-edit"><select id="detail-status" value={statusDraft} onChange={(event) => setStatusDraft(event.target.value as Status)}><option value="pending">Pending</option><option value="completed">Completed</option><option value="overdue">Overdue</option><option value="cancelled">Cancelled</option><option value="updated">Updated</option></select><button onClick={() => void updateStatus(selectedCommitment, statusDraft)} disabled={actionId === selectedCommitment.id}>Save status</button></div></div>
            <div className="detail-field"><label>Evidence</label><blockquote className="evidence-quote">{selectedCommitment.evidence || "No evidence was recorded."}</blockquote></div>
            <div className="detail-provenance"><span>Source: {selectedCommitment.source}</span>{selectedCommitment.model && <span>Model: {selectedCommitment.model}</span>}{selectedCommitment.context_required && <span>Context-aware extraction</span>}</div>
            <div className="history-section"><h3>History</h3>{detailsLoading ? <p className="muted-copy">Loading history…</p> : history.length ? history.map((entry) => <div className="history-entry" key={entry.id}><span>{new Date(entry.changed_at).toLocaleString()}</span><strong>{entry.old_status && entry.new_status && entry.old_status !== entry.new_status ? `${entry.old_status} → ${entry.new_status}` : `${entry.old_deadline ?? "No deadline"} → ${entry.new_deadline ?? "No deadline"}`}</strong>{entry.reason && <small>{entry.reason}</small>}</div>) : <p className="muted-copy">No changes recorded yet.</p>}</div>
            <div className="modal-footer"><button className="button button-outline" onClick={() => void togglePin(selectedCommitment)}><Icon name="pin" size={15} />{selectedCommitment.is_pinned ? "Unpin" : "Pin"}</button><button className="button button-primary" onClick={() => setSelectedCommitment(null)}>Done</button></div>
          </section>
        </div>
      )}

      {showSettings && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowSettings(false); }}><section className="settings-modal" role="dialog" aria-modal="true" aria-labelledby="settings-title"><div className="modal-heading"><div><p className="eyebrow">PREFERENCES</p><h2 id="settings-title">Settings</h2></div><button className="icon-button" aria-label="Close settings" onClick={() => setShowSettings(false)}><Icon name="close" /></button></div><div className="setting-row"><span><strong>API connection</strong><small>{API_BASE}</small></span><span className={`api-status ${apiOnline ? "online" : "offline"}`}><i />{apiOnline ? "Connected" : "Offline"}</span></div><div className="setting-row"><span><strong>AI extraction</strong><small>Chat text is sent to OpenRouter only when enabled per import.</small></span><Icon name="sparkles" /></div><div className="setting-row"><span><strong>Workspace data</strong><small>Commitments are stored in the local SQLite database.</small></span><Icon name="check" /></div><button className="button button-primary settings-done" onClick={() => setShowSettings(false)}>Done</button></section></div>}
    </div>
  );
}

export default App;
