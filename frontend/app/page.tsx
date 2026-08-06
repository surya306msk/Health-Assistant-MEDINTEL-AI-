"use client";

import { FormEvent, useMemo, useState, useEffect, useRef } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Legend,
} from "recharts";
import {
  askChat,
  fetchSummary,
  fetchTimeline,
  uploadReport,
  fetchAdminPatients,
  fetchAdminReports,
  deleteAdminPatient,
  deleteAdminReport,
  fetchReminders,
  toggleReminder,
  fetchPatientByName,
  type SummaryResponse,
  type TimelineResponse,
  type UploadResult,
  type AdminPatient,
  type AdminReport,
  type Reminder,
} from "@/lib/api";

type Tab = "overview" | "timeline" | "chat" | "summary" | "reminders";

const GLOSSARY: Record<string, string> = {
  "Hemoglobin": "Protein in red blood cells that carries oxygen throughout your body.",
  "Cholesterol": "A waxy substance found in your blood, crucial for cell building but high levels increase heart disease risk.",
  "HbA1c": "Average blood sugar level over the past 2 to 3 months, key for diabetes tracking.",
  "eGFR": "Estimated Glomerular Filtration Rate; shows how well your kidneys are filtering waste.",
  "Glucose": "The primary sugar found in blood, serving as the body's main source of energy.",
  "Triglycerides": "A type of fat (lipid) found in your blood, high levels can stiffen arteries.",
  "Platelets": "Blood cells that help your body form clots to stop bleeding."
};

const CHART_COLORS = ["#6366f1", "#14b8a6", "#ec4899", "#f59e0b", "#3b82f6"];

export default function HomePage() {
  // Main Workspace states
  const [patientName, setPatientName] = useState("John Doe");
  const [patientId, setPatientId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [upload, setUpload] = useState<UploadResult | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [summary, setSummary] = useState<SummaryResponse | null>(null);
  const [question, setQuestion] = useState("What is hemoglobin?");
  const [messages, setMessages] = useState<{ role: "user" | "assistant"; text: string }[]>(
    []
  );

  // Translation state
  const [language, setLanguage] = useState("en");

  // Multi-test Timeline states
  const [selectedTests, setSelectedTests] = useState<string[]>([]);

  // Reminders tab states
  const [reminders, setReminders] = useState<Reminder[]>([]);

  // Glossary state
  const [glossaryTerm, setGlossaryTerm] = useState<string | null>(null);

  // Admin / MedIntel View states
  const [showAdmin, setShowAdmin] = useState(false);
  const [adminUsername, setAdminUsername] = useState("");
  const [adminPassword, setAdminPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [adminAuthHeader, setAdminAuthHeader] = useState<string | null>(null);
  const [adminTab, setAdminTab] = useState<"patients" | "reports">("patients");
  const [adminPatients, setAdminPatients] = useState<AdminPatient[]>([]);
  const [adminReports, setAdminReportList] = useState<AdminReport[]>([]);
  const [adminError, setAdminError] = useState<string | null>(null);
  const [adminSuccess, setAdminSuccess] = useState<string | null>(null);

  const chatEndRef = useRef<HTMLDivElement>(null);

  // Load saved patient session from localStorage on mount
  useEffect(() => {
    const savedId = localStorage.getItem("medintel_patient_id");
    const savedName = localStorage.getItem("medintel_patient_name");
    if (savedId) {
      setPatientId(savedId);
      const cleanId = savedId.includes("_") ? savedId.split("_")[0] : savedId;
      fetchTimeline(cleanId).then(setTimeline).catch(() => {});
      fetchSummary(cleanId, "en").then(setSummary).catch(() => {});
    }
    if (savedName) setPatientName(savedName);
  }, []);

  // Save patientId to localStorage on changes
  useEffect(() => {
    if (patientId) {
      localStorage.setItem("medintel_patient_id", patientId);
    } else {
      localStorage.removeItem("medintel_patient_id");
    }
  }, [patientId]);

  // Save patientName to localStorage on changes
  useEffect(() => {
    if (patientName) {
      localStorage.setItem("medintel_patient_name", patientName);
    } else {
      localStorage.removeItem("medintel_patient_name");
    }
  }, [patientName]);

  // Auto-scroll to the bottom of the chat log when new messages arrive or when busy status changes
  useEffect(() => {
    if (tab === "chat") {
      chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, busy, tab]);

  // Combined chart data for multi-test comparison plotting
  const combinedChartData = useMemo(() => {
    if (!timeline?.series) return [];
    const dateMap: Record<string, any> = {};
    timeline.series.forEach((s) => {
      if (!selectedTests.includes(s.test_name)) return;
      s.points.forEach((p) => {
        const d = p.date || "—";
        if (!dateMap[d]) dateMap[d] = { date: d };
        dateMap[d][s.test_name] = p.value;
      });
    });
    return Object.values(dateMap).sort((a: any, b: any) => {
      if (a.date === "—") return 1;
      if (b.date === "—") return -1;
      return a.date.localeCompare(b.date);
    });
  }, [timeline, selectedTests]);

  // Select all tests automatically on timeline update
  useEffect(() => {
    if (timeline?.series?.length) {
      setSelectedTests(timeline.series.map((s) => s.test_name));
    }
  }, [timeline]);

  // Reload summary when language translates
  useEffect(() => {
    if (patientId) {
      loadSummary(false); // Fetch but don't force tab switch
    }
  }, [language, patientId]);

  // Helper to parse simple markdown bold and lists
  const renderMarkdown = (text: string) => {
    if (!text) return null;
    const lines = text.split("\n");
    const elements: React.ReactNode[] = [];
    let currentList: React.ReactNode[] = [];

    const parseInline = (str: string) => {
      const parts = str.split("**");
      return parts.map((part, idx) => {
        if (idx % 2 === 1) {
          return <strong key={idx}>{part}</strong>;
        }
        return part;
      });
    };

    lines.forEach((line, idx) => {
      const trimmed = line.trim();
      if (trimmed.startsWith("### ")) {
        if (currentList.length > 0) {
          elements.push(<ul key={`ul-${idx}`} className="md-list">{currentList}</ul>);
          currentList = [];
        }
        const content = trimmed.substring(4);
        elements.push(<h3 key={`h3-${idx}`} style={{ fontSize: "1.1rem", margin: "1rem 0 0.5rem 0", color: "var(--accent)" }}>{parseInline(content)}</h3>);
      } else if (trimmed.startsWith("## ")) {
        if (currentList.length > 0) {
          elements.push(<ul key={`ul-${idx}`} className="md-list">{currentList}</ul>);
          currentList = [];
        }
        const content = trimmed.substring(3);
        elements.push(<h2 key={`h2-${idx}`} style={{ fontSize: "1.25rem", margin: "1.2rem 0 0.6rem 0", color: "var(--accent)" }}>{parseInline(content)}</h2>);
      } else if (trimmed.startsWith("# ")) {
        if (currentList.length > 0) {
          elements.push(<ul key={`ul-${idx}`} className="md-list">{currentList}</ul>);
          currentList = [];
        }
        const content = trimmed.substring(2);
        elements.push(<h1 key={`h1-${idx}`} style={{ fontSize: "1.4rem", margin: "1.4rem 0 0.7rem 0", color: "var(--accent)" }}>{parseInline(content)}</h1>);
      } else if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
        const content = trimmed.substring(2);
        currentList.push(<li key={`li-${idx}`}>{parseInline(content)}</li>);
      } else {
        if (currentList.length > 0) {
          elements.push(
            <ul key={`ul-${idx}`} className="md-list">
              {currentList}
            </ul>
          );
          currentList = [];
        }
        if (trimmed === "") {
          elements.push(<div key={`br-${idx}`} className="md-br" />);
        } else {
          elements.push(
            <p key={`p-${idx}`} className="md-p">
              {parseInline(line)}
            </p>
          );
        }
      }
    });

    if (currentList.length > 0) {
      elements.push(
        <ul key={`ul-end`} className="md-list">
          {currentList}
        </ul>
      );
    }

    return <div className="markdown-body">{elements}</div>;
  };

  // Helper to get raw UUID from formatted patientId
  const getRawPatientId = (idStr: string) => {
    const trimmed = idStr.trim();
    if (trimmed.includes("_")) {
      return trimmed.split("_")[0];
    }
    return trimmed;
  };

  async function onUpload(e: FormEvent) {
    e.preventDefault();
    if (!file) {
      setError("Choose a PDF or image report first.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("patient_name", patientName);
      const cleanId = getRawPatientId(patientId);
      if (cleanId) form.append("patient_id", cleanId);
      const result = await uploadReport(form);
      setUpload(result);
      
      const formattedId = `${result.patient_id}_${patientName.replace(/\s+/g, "")}`;
      setPatientId(formattedId);
      setTab("overview");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleLoadPatientByName() {
    if (!patientName.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await fetchPatientByName(patientName.trim());
      const formattedId = `${res.id}_${res.name.replace(/\s+/g, "")}`;
      setPatientId(formattedId);
      setTimeline(await fetchTimeline(res.id));
      setSummary(await fetchSummary(res.id, language));
      setTab("overview");
      setUpload(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Patient not found");
    } finally {
      setBusy(false);
    }
  }

  async function loadTimeline() {
    const cleanId = getRawPatientId(patientId);
    if (!cleanId) return;
    setBusy(true);
    setError(null);
    try {
      setTimeline(await fetchTimeline(cleanId));
      setTab("timeline");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Timeline failed");
    } finally {
      setBusy(false);
    }
  }

  async function loadSummary(switchTab: boolean = true) {
    const cleanId = getRawPatientId(patientId);
    if (!cleanId) return;
    setBusy(true);
    setError(null);
    try {
      setSummary(await fetchSummary(cleanId, language));
      if (switchTab) setTab("summary");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Summary failed");
    } finally {
      setBusy(false);
    }
  }

  async function loadRemindersData() {
    const cleanId = getRawPatientId(patientId);
    if (!cleanId) return;
    setBusy(true);
    setError(null);
    try {
      setReminders(await fetchReminders(cleanId));
      setTab("reminders");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reminders failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleReminder(id: string) {
    setBusy(true);
    try {
      await toggleReminder(id);
      const cleanId = getRawPatientId(patientId);
      setReminders(await fetchReminders(cleanId));
    } catch (err) {
      setError("Failed to update reminder status.");
    } finally {
      setBusy(false);
    }
  }

  async function onChat(e: FormEvent) {
    e.preventDefault();
    const cleanId = getRawPatientId(patientId);
    if (!cleanId || !question.trim()) return;
    const currentQuestion = question.trim();
    setQuestion(""); // Immediately clear the question box
    setBusy(true);
    setError(null);
    setMessages((m) => [...m, { role: "user", text: currentQuestion }]);
    try {
      const res = await askChat(cleanId, currentQuestion, language);
      setMessages((m) => [...m, { role: "assistant", text: res.answer }]);
      setTab("chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat failed");
    } finally {
      setBusy(false);
    }
  }

  function handleTestCheckboxChange(testName: string) {
    setSelectedTests((prev) =>
      prev.includes(testName)
        ? prev.filter((t) => t !== testName)
        : [...prev, testName]
    );
  }

  // Admin / MedIntel API logic
  function getAdminAuthHeader(user: string, pass: string): string {
    return `Basic ${btoa(`${user}:${pass}`)}`;
  }

  async function handleAdminLogin(e: FormEvent) {
    e.preventDefault();
    if (!adminUsername.trim() || !adminPassword.trim()) return;
    setBusy(true);
    setAdminError(null);
    try {
      const header = getAdminAuthHeader(adminUsername, adminPassword);
      await fetchAdminPatients(header);
      setAdminAuthHeader(header);
      setAdminSuccess("Authenticated successfully!");
      setTimeout(() => setAdminSuccess(null), 3000);
    } catch (err) {
      setAdminError("Invalid username or password.");
    } finally {
      setBusy(false);
    }
  }

  async function loadAdminData() {
    if (!adminAuthHeader) return;
    setBusy(true);
    setAdminError(null);
    try {
      if (adminTab === "patients") {
        setAdminPatients(await fetchAdminPatients(adminAuthHeader));
      } else {
        setAdminReportList(await fetchAdminReports(adminAuthHeader));
      }
    } catch (err) {
      setAdminError("Failed to fetch database records.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (adminAuthHeader && showAdmin) {
      loadAdminData();
    }
  }, [adminAuthHeader, adminTab, showAdmin]);

  async function handleDeletePatient(id: string) {
    if (!adminAuthHeader) return;
    if (!confirm("Are you sure you want to delete this patient and all associated reports/lab tests?")) return;
    setBusy(true);
    setAdminError(null);
    try {
      await deleteAdminPatient(id, adminAuthHeader);
      setAdminSuccess("Patient deleted.");
      setTimeout(() => setAdminSuccess(null), 3000);
      loadAdminData();
    } catch (err) {
      setAdminError("Delete patient failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteReport(id: string) {
    if (!adminAuthHeader) return;
    if (!confirm("Are you sure you want to delete this report?")) return;
    setBusy(true);
    setAdminError(null);
    try {
      await deleteAdminReport(id, adminAuthHeader);
      setAdminSuccess("Report deleted.");
      setTimeout(() => setAdminSuccess(null), 3000);
      loadAdminData();
    } catch (err) {
      setAdminError("Delete report failed.");
    } finally {
      setBusy(false);
    }
  }

  function handleAdminLogout() {
    setAdminAuthHeader(null);
    setAdminUsername("");
    setAdminPassword("");
    setAdminPatients([]);
    setAdminReportList([]);
    setAdminError(null);
  }

  return (
    <main className="app-shell">
      <header className="no-print" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "1rem", marginBottom: "2rem" }}>
        <div>
          <h1 className="brand">MedIntel AI</h1>
          <p className="tagline">
            Multi-agent intelligence for medical reports — OCR, extraction, risk
            trends, RAG answers, and doctor-ready summaries.
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
          {/* Language selector */}
          <div className="language-selector" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>🌐</span>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="tab"
              style={{ padding: "0.35rem 0.75rem", background: "rgba(0, 0, 0, 0.2)" }}
            >
              <option value="en">English</option>
              <option value="es">Español</option>
              <option value="hi">हिन्दी</option>
              <option value="fr">Français</option>
              <option value="de">Deutsch</option>
            </select>
          </div>
          
          <button
            onClick={() => {
              setShowAdmin(!showAdmin);
              setAdminError(null);
              setAdminSuccess(null);
            }}
            className="btn secondary"
            style={{ whiteSpace: "nowrap" }}
          >
            {showAdmin ? "Workspace" : "MedIntel"}
          </button>
        </div>
      </header>

      <p className="disclaimer no-print">
        Assists clinicians and patients. Does not diagnose or prescribe.
      </p>

      {showAdmin ? (
        /* Admin view named "MedIntel" */
        <div className="no-print" style={{ marginTop: "1.5rem" }}>
          {!adminAuthHeader ? (
            /* Login view */
            <section className="panel" style={{ maxWidth: "500px", margin: "0 auto" }}>
              {busy && (
                <div className="loading-bar">
                  <div className="loading-bar-progress"></div>
                </div>
              )}
              <h2>MedIntel Administration</h2>
              <p className="help">Provide administrative credentials to inspect the database.</p>
              
              <form onSubmit={handleAdminLogin}>
                <div className="field">
                  <label htmlFor="adminUser">Username</label>
                  <input
                    id="adminUser"
                    type="text"
                    value={adminUsername}
                    onChange={(e) => setAdminUsername(e.target.value)}
                    required
                    placeholder="admin"
                  />
                </div>
                
                <div className="field">
                  <label htmlFor="adminPass">Password</label>
                  <div className="password-field-wrapper">
                    <input
                      id="adminPass"
                      type={showPassword ? "text" : "password"}
                      value={adminPassword}
                      onChange={(e) => setAdminPassword(e.target.value)}
                      required
                      placeholder="••••••••"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="toggle-password-btn"
                      title={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? "👁️" : "👁️‍🗨️"}
                    </button>
                  </div>
                </div>
                
                <button className="btn" type="submit" disabled={busy} style={{ width: "100%", marginTop: "1.25rem" }}>
                  {busy ? "Authenticating…" : "Login"}
                </button>
              </form>
              {adminError && <p className="status error" style={{ marginTop: "1rem" }}>{adminError}</p>}
            </section>
          ) : (
            /* Admin dashboard view */
            <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
              {adminSuccess && (
                <p className="status" style={{ color: "var(--accent)", background: "rgba(99,102,241,0.08)", padding: "0.75rem 1rem", borderRadius: "10px", border: "1px solid rgba(99,102,241,0.15)" }}>
                  {adminSuccess}
                </p>
              )}
              {adminError && <p className="status error">{adminError}</p>}
              
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "1rem" }}>
                <div className="tabs" style={{ margin: "0" }}>
                  <button
                    type="button"
                    className={`tab ${adminTab === "patients" ? "active" : ""}`}
                    onClick={() => setAdminTab("patients")}
                    disabled={busy}
                  >
                    Patients ({adminPatients.length})
                  </button>
                  <button
                    type="button"
                    className={`tab ${adminTab === "reports" ? "active" : ""}`}
                    onClick={() => setAdminTab("reports")}
                    disabled={busy}
                  >
                    Reports ({adminReports.length})
                  </button>
                </div>
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <button onClick={loadAdminData} className="btn secondary" style={{ padding: "0.45rem 1rem", fontSize: "0.85rem" }} disabled={busy}>
                    Refresh
                  </button>
                  <button onClick={handleAdminLogout} className="btn secondary" style={{ padding: "0.45rem 1rem", fontSize: "0.85rem", borderColor: "var(--danger)" }}>
                    Logout
                  </button>
                </div>
              </div>

              <section className="panel" style={{ padding: "1.5rem" }}>
                {busy && (
                  <div className="loading-bar">
                    <div className="loading-bar-progress"></div>
                  </div>
                )}
                
                <h2 style={{ textTransform: "capitalize", marginBottom: "1.25rem" }}>Database {adminTab}</h2>

                <div style={{ overflowX: "auto" }}>
                  {adminTab === "patients" ? (
                    adminPatients.length === 0 ? (
                      <p className="status">No patients registered in the database.</p>
                    ) : (
                      <table className="admin-table">
                        <thead>
                          <tr>
                            <th>Patient Name</th>
                            <th>Patient ID</th>
                            <th>DOB</th>
                            <th>Gender</th>
                            <th>Reports</th>
                            <th>Reminders</th>
                            <th>Created At</th>
                            <th>Action</th>
                          </tr>
                        </thead>
                        <tbody>
                          {adminPatients.map((p) => (
                            <tr key={p.id}>
                              <td><strong>{p.name}</strong></td>
                              <td><code>{p.id}</code></td>
                              <td>{p.dob || "—"}</td>
                              <td>{p.gender || "—"}</td>
                              <td>{p.reports_count}</td>
                              <td>{p.reminders_count}</td>
                              <td style={{ fontSize: "0.85rem", opacity: 0.85 }}>{new Date(p.created_at).toLocaleDateString()}</td>
                              <td>
                                <button
                                  onClick={() => handleDeletePatient(p.id)}
                                  className="btn secondary"
                                  style={{ padding: "0.35rem 0.75rem", fontSize: "0.8rem", color: "var(--danger)", borderColor: "rgba(239,68,68,0.2)" }}
                                  disabled={busy}
                                >
                                  Delete
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )
                  ) : (
                    adminReports.length === 0 ? (
                      <p className="status">No reports uploaded in the database.</p>
                    ) : (
                      <table className="admin-table">
                        <thead>
                          <tr>
                            <th>Report ID</th>
                            <th>Patient ID / Name</th>
                            <th>Report Date</th>
                            <th>File Location</th>
                            <th>Created At</th>
                            <th>Action</th>
                          </tr>
                        </thead>
                        <tbody>
                          {adminReports.map((r) => (
                            <tr key={r.id}>
                              <td><code>{r.id}</code></td>
                              <td>
                                <div><strong>{r.patient_name}</strong></div>
                                <code style={{ fontSize: "0.75rem", opacity: 0.75 }}>{r.patient_id}</code>
                              </td>
                              <td>{r.report_date || "—"}</td>
                              <td style={{ fontSize: "0.85rem", maxWidth: "250px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                                <code>{r.pdf_path}</code>
                              </td>
                              <td style={{ fontSize: "0.85rem", opacity: 0.85 }}>{new Date(r.created_at).toLocaleDateString()}</td>
                              <td>
                                <button
                                  onClick={() => handleDeleteReport(r.id)}
                                  className="btn secondary"
                                  style={{ padding: "0.35rem 0.75rem", fontSize: "0.8rem", color: "var(--danger)", borderColor: "rgba(239,68,68,0.2)" }}
                                  disabled={busy}
                                >
                                  Delete
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )
                  )}
                </div>
              </section>
            </div>
          )}
        </div>
      ) : (
        /* Default Upload / Workspace view */
        <div className="grid">
          <section className="panel no-print">
            {busy && (
              <div className="loading-bar">
                <div className="loading-bar-progress"></div>
              </div>
            )}
            <h2>Upload report</h2>
            <p className="help">PDF, image, or text file. Agents run OCR → extract → risk → summary.</p>
            <form onSubmit={onUpload}>
              <div className="field">
                <label htmlFor="patientName">Patient name</label>
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <input
                    id="patientName"
                    value={patientName}
                    onChange={(e) => setPatientName(e.target.value)}
                    required
                    style={{ flex: 1 }}
                  />
                  <button
                    type="button"
                    className="btn secondary"
                    style={{ padding: "0.35rem 0.8rem", fontSize: "0.85rem", whiteSpace: "nowrap" }}
                    onClick={handleLoadPatientByName}
                    disabled={busy || !patientName.trim()}
                  >
                    Load
                  </button>
                </div>
              </div>
              <div className="field">
                <label htmlFor="patientId">Existing patient ID (optional)</label>
                <input
                  id="patientId"
                  value={patientId}
                  onChange={(e) => setPatientId(e.target.value)}
                  placeholder="patientid_patientname"
                />
              </div>
              <div className="field">
                <label htmlFor="file">Report file</label>
                <input
                  id="file"
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,.txt,application/pdf,image/*,text/plain"
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                />
                <span className="help-text">Supported formats: PDF, PNG, JPG, JPEG, TXT</span>
              </div>
              <button className="btn" type="submit" disabled={busy}>
                {busy ? "Processing…" : "Run agents"}
              </button>
            </form>
            {error && <p className="status error">{error}</p>}
            {upload && (
              <p className="status">
                Saved report {upload.report_id} · {upload.extracted_tests}{" "}
                tests · patient {upload.patient_id}
              </p>
            )}
          </section>

          <section className="panel printable-panel">
            {busy && (
              <div className="loading-bar no-print">
                <div className="loading-bar-progress"></div>
              </div>
            )}
            <div className="workspace-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2>Workspace</h2>
              {/* PDF/Print export trigger */}
              {patientId && (
                <button
                  onClick={() => window.print()}
                  className="btn secondary no-print"
                  style={{ padding: "0.4rem 0.9rem", fontSize: "0.82rem" }}
                >
                  Export PDF
                </button>
              )}
            </div>
            <p className="help no-print">Explore results after an upload.</p>
            <div className="tabs no-print">
              <button
                type="button"
                className={`tab ${tab === "overview" ? "active" : ""}`}
                onClick={() => setTab("overview")}
              >
                Overview
              </button>
              <button
                type="button"
                className={`tab ${tab === "timeline" ? "active" : ""}`}
                onClick={loadTimeline}
                disabled={!patientId || busy}
              >
                Timeline
              </button>
              <button
                type="button"
                className={`tab ${tab === "summary" ? "active" : ""}`}
                onClick={() => loadSummary(true)}
                disabled={!patientId || busy}
              >
                Summary
              </button>
              <button
                type="button"
                className={`tab ${tab === "reminders" ? "active" : ""}`}
                onClick={loadRemindersData}
                disabled={!patientId || busy}
              >
                Reminders
              </button>
              <button
                type="button"
                className={`tab ${tab === "chat" ? "active" : ""}`}
                onClick={() => setTab("chat")}
                disabled={!patientId}
              >
                Ask
              </button>
            </div>

            {tab === "overview" && (
              <>
                {upload?.risk_flags?.length ? (
                  <div className="flags">
                    {upload.risk_flags.map((f, i) => (
                      <div
                        key={`${f.name}-${i}`}
                        className={`flag ${f.priority === "Critical" ? "critical" : ""}`}
                      >
                        <span className="test-name-with-info">
                          <strong>{f.name}</strong>
                          {f.name && GLOSSARY[f.name] && (
                            <button
                              type="button"
                              className="info-trigger"
                              onClick={() => setGlossaryTerm(f.name || null)}
                              title="Learn more"
                            >
                              ℹ️
                            </button>
                          )}
                        </span>{" "}
                        — {f.status} ({f.priority})
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="status no-print">Risk flags appear here after upload.</p>
                )}
                {upload?.summary && <div className="pre">{renderMarkdown(summary?.summary || upload.summary)}</div>}
              </>
            )}

            {tab === "timeline" && (
              <>
                {timeline?.series?.length ? (
                  <>
                    {/* Multitest checkbox selector */}
                    <div className="no-print" style={{ marginBottom: "1rem" }}>
                      <p style={{ fontSize: "0.85rem", fontWeight: "600", color: "var(--muted)", marginBottom: "0.5rem" }}>
                        Compare Lab Tests:
                      </p>
                      <div style={{ display: "flex", gap: "0.5rem 0.8rem", flexWrap: "wrap" }}>
                        {timeline.series.map((s) => (
                          <label key={s.test_name} style={{ display: "flex", alignItems: "center", gap: "0.25rem", fontSize: "0.85rem", cursor: "pointer" }}>
                            <input
                              type="checkbox"
                              checked={selectedTests.includes(s.test_name)}
                              onChange={() => handleTestCheckboxChange(s.test_name)}
                            />
                            {s.test_name}
                          </label>
                        ))}
                      </div>
                    </div>

                    <div className="chart-wrap">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={combinedChartData}>
                          <CartesianGrid stroke="rgba(232,242,239,0.12)" />
                          <XAxis dataKey="date" stroke="#9bb5ae" />
                          <YAxis stroke="#9bb5ae" />
                          <Tooltip contentStyle={{ background: "var(--bg-elevated)", borderColor: "var(--line)", color: "var(--ink)", borderRadius: "8px" }} />
                          <Legend />
                          {selectedTests.map((test, index) => (
                            <Line
                              key={test}
                              type="monotone"
                              dataKey={test}
                              stroke={CHART_COLORS[index % CHART_COLORS.length]}
                              strokeWidth={2}
                              dot
                              name={test}
                            />
                          ))}
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                    {timeline.series.map((s) => {
                      if (!selectedTests.includes(s.test_name)) return null;
                      return (
                        <p key={s.test_name} className="status">
                          <strong>{s.test_name}:</strong> {s.trend_summary}
                        </p>
                      );
                    })}
                  </>
                ) : (
                  <p className="status no-print">Upload multiple reports to see trends.</p>
                )}
              </>
            )}

            {tab === "summary" && (
              <>
                {summary ? (
                  <div className="pre">{renderMarkdown(summary.summary)}</div>
                ) : (
                  <p className="status no-print">Load a doctor-ready summary.</p>
                )}
              </>
            )}

            {tab === "reminders" && (
              <div style={{ marginTop: "1rem" }}>
                <h3>Follow-up Reminders</h3>
                {reminders.length === 0 ? (
                  <p className="status">No follow-up action reminders identified.</p>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", marginTop: "1rem" }}>
                    {reminders.map((r) => (
                      <div
                        key={r.id}
                        className={`flag ${r.status === "completed" ? "completed-reminder" : ""}`}
                        style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderLeftColor: r.status === "completed" ? "var(--muted)" : "var(--accent)" }}
                      >
                        <div>
                          <div style={{ textDecoration: r.status === "completed" ? "line-through" : "none", color: r.status === "completed" ? "var(--muted)" : "var(--ink)" }}>
                            {r.message}
                          </div>
                          {r.due_date && (
                            <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginTop: "0.2rem" }}>
                              Due Date: {new Date(r.due_date).toLocaleDateString()}
                            </div>
                          )}
                        </div>
                        <button
                          onClick={() => handleToggleReminder(r.id)}
                          className="btn secondary no-print"
                          style={{ padding: "0.3rem 0.6rem", fontSize: "0.75rem" }}
                          disabled={busy}
                        >
                          {r.status === "completed" ? "Undo" : "Complete"}
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {tab === "chat" && (
              <>
                <div className="chat-log">
                  {messages.map((m, i) => (
                    <div key={i} className={`bubble ${m.role}`}>
                      <div className="bubble-sender">{m.role === "user" ? "You" : "MedIntel AI"}</div>
                      <div className="bubble-content">
                        {m.role === "assistant" ? renderMarkdown(m.text) : m.text}
                      </div>
                    </div>
                  ))}
                  {busy && (
                    <div className="bubble assistant thinking">
                      <div className="bubble-sender">MedIntel AI</div>
                      <div className="typing-indicator">
                        <span></span>
                        <span></span>
                        <span></span>
                      </div>
                    </div>
                  )}
                  <div ref={chatEndRef} />
                </div>
                <form onSubmit={onChat} className="no-print">
                  <div className="field">
                    <label htmlFor="q">Question</label>
                    <textarea
                      id="q"
                      rows={3}
                      value={question}
                      onChange={(e) => setQuestion(e.target.value)}
                      placeholder="Ask a question about the report..."
                    />
                  </div>
                  <button className="btn secondary" type="submit" disabled={busy || !patientId}>
                    Ask MedIntel
                  </button>
                </form>
              </>
            )}
          </section>
        </div>
      )}

      {/* Glossary Modal Overlay */}
      {glossaryTerm && (
        <div className="glossary-overlay no-print" onClick={() => setGlossaryTerm(null)}>
          <div className="glossary-modal" onClick={(e) => e.stopPropagation()}>
            <h3>{glossaryTerm}</h3>
            <p>{GLOSSARY[glossaryTerm]}</p>
            <button className="btn secondary" style={{ marginTop: "1rem" }} onClick={() => setGlossaryTerm(null)}>
              Close
            </button>
          </div>
        </div>
      )}
    </main>
  );
}
