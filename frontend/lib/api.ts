const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type UploadResult = {
  report_id: string;
  patient_id: string;
  extracted_tests: number;
  risk_flags: { name?: string; status?: string; priority?: string }[];
  summary?: string | null;
  message: string;
};

export type TimelineResponse = {
  patient_id: string;
  series: {
    test_name: string;
    trend_summary?: string | null;
    points: { date?: string | null; value?: number | null; status?: string | null }[];
  }[];
};

export type ChatResponse = {
  answer: string;
  sources: string[];
  disclaimer: string;
};

export type SummaryResponse = {
  patient_id: string;
  summary: string;
  abnormal: string[];
  improved: string[];
  recommendations: string[];
};

export type AdminPatient = {
  id: string;
  name: string;
  dob?: string | null;
  gender?: string | null;
  created_at: string;
  reports_count: number;
  reminders_count: number;
};

export type AdminReport = {
  id: string;
  patient_id: string;
  patient_name: string;
  report_date?: string | null;
  pdf_path: string;
  created_at: string;
};

export type Reminder = {
  id: string;
  patient_id: string;
  message: string;
  due_date?: string | null;
  related_test?: string | null;
  status: "pending" | "completed";
  created_at: string;
};

async function handleResponseError(res: Response, defaultMessage: string): Promise<never> {
  try {
    const json = await res.json();
    if (json && typeof json.detail === "string") {
      throw new Error(json.detail);
    }
    if (json && typeof json.detail === "object" && json.detail.message) {
      throw new Error(json.detail.message);
    }
    throw new Error(json.message || defaultMessage);
  } catch (err) {
    if (err instanceof Error) {
      throw err;
    }
    try {
      const text = await res.text();
      throw new Error(text || defaultMessage);
    } catch {
      throw new Error(defaultMessage);
    }
  }
}

export async function uploadReport(form: FormData): Promise<UploadResult> {
  const res = await fetch(`${API_URL}/api/upload`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    await handleResponseError(res, "Upload failed");
  }
  return res.json();
}

export async function fetchTimeline(patientId: string): Promise<TimelineResponse> {
  const res = await fetch(`${API_URL}/api/timeline?patient_id=${patientId}`);
  if (!res.ok) {
    await handleResponseError(res, "Failed to load timeline");
  }
  return res.json();
}

export async function fetchSummary(patientId: string, lang?: string): Promise<SummaryResponse> {
  const url = lang ? `${API_URL}/api/summary?patient_id=${patientId}&lang=${lang}` : `${API_URL}/api/summary?patient_id=${patientId}`;
  const res = await fetch(url);
  if (!res.ok) {
    await handleResponseError(res, "Failed to load summary");
  }
  return res.json();
}

export async function askChat(patientId: string, question: string, lang?: string): Promise<ChatResponse> {
  const res = await fetch(`${API_URL}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ patient_id: patientId, question, lang }),
  });
  if (!res.ok) {
    await handleResponseError(res, "Chat request failed");
  }
  return res.json();
}

export async function fetchPatientByName(name: string): Promise<{ id: string; name: string }> {
  const res = await fetch(`${API_URL}/api/patients/by-name/${encodeURIComponent(name)}`);
  if (!res.ok) {
    await handleResponseError(res, "Patient not found");
  }
  return res.json();
}

export async function fetchAdminPatients(authHeader: string): Promise<AdminPatient[]> {
  const res = await fetch(`${API_URL}/api/admin/patients`, {
    headers: { "Authorization": authHeader },
  });
  if (!res.ok) {
    await handleResponseError(res, "Failed to load admin patients. Invalid credentials?");
  }
  return res.json();
}

export async function fetchAdminReports(authHeader: string): Promise<AdminReport[]> {
  const res = await fetch(`${API_URL}/api/admin/reports`, {
    headers: { "Authorization": authHeader },
  });
  if (!res.ok) {
    await handleResponseError(res, "Failed to load admin reports.");
  }
  return res.json();
}

export async function deleteAdminPatient(patientId: string, authHeader: string): Promise<void> {
  const res = await fetch(`${API_URL}/api/admin/patients/${patientId}`, {
    method: "DELETE",
    headers: { "Authorization": authHeader },
  });
  if (!res.ok) {
    await handleResponseError(res, "Failed to delete patient.");
  }
}

export async function deleteAdminReport(reportId: string, authHeader: string): Promise<void> {
  const res = await fetch(`${API_URL}/api/admin/reports/${reportId}`, {
    method: "DELETE",
    headers: { "Authorization": authHeader },
  });
  if (!res.ok) {
    await handleResponseError(res, "Failed to delete report.");
  }
}

export async function fetchReminders(patientId: string): Promise<Reminder[]> {
  const res = await fetch(`${API_URL}/api/reminders?patient_id=${patientId}`);
  if (!res.ok) {
    await handleResponseError(res, "Failed to load reminders.");
  }
  return res.json();
}

export async function toggleReminder(reminderId: string): Promise<{ status: string; new_status: string }> {
  const res = await fetch(`${API_URL}/api/reminders/${reminderId}/toggle`, {
    method: "POST"
  });
  if (!res.ok) {
    await handleResponseError(res, "Failed to toggle reminder status.");
  }
  return res.json();
}
