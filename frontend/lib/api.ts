// Every backend call lives here. Absolute URLs from NEXT_PUBLIC_API_URL (contract:
// no Next.js API routes, rewrites or proxies).
import { AssessmentRequest, AssessmentResult, ClinicianStatus, Question } from "./types";
import { mockConfig, mockQueue, mockQuestions, mockResults } from "./mocks";
import { normaliseRef } from "./ref";

const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

export type ApiError = Error & { status: number };

function apiError(message: string, status: number): ApiError {
  const error = new Error(message) as ApiError;
  error.status = status;
  return error;
}

export function errorStatus(error: unknown): number | undefined {
  return typeof error === "object" && error !== null && "status" in error ? (error as ApiError).status : undefined;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...options?.headers },
    });
  } catch {
    // Network failure: backend down or CORS. status 0 = no response.
    throw apiError("Cannot reach the ENDOSIGNAL server. Check that the backend is running.", 0);
  }
  if (!response.ok) {
    let message = "Something went wrong";
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail)) message = body.detail.map((item: { msg?: string }) => item.msg).join("; ");
    } catch {}
    throw apiError(message, response.status);
  }
  return response.json();
}

// Mock mode mirrors the real API, including 401 and 404, so the UI paths are testable.
const mockDelay = <T,>(value: T) => new Promise<T>((resolve) => setTimeout(() => resolve(structuredClone(value)), 250));
const mockFind = (ref: string) => mockQueue.find((item) => item.ref_code === normaliseRef(ref));

export const api = {
  getHealth: () => USE_MOCKS ? mockDelay({ status: "ok" }) : request<{ status: string }>("/api/health"),
  getConfig: () => USE_MOCKS ? mockDelay(mockConfig) : request<{ sms_enabled: boolean; ussd_enabled: boolean }>("/api/config"),
  getQuestions: () => USE_MOCKS ? mockDelay(mockQuestions) : request<Question[]>("/api/questions"),
  createAssessment: (body: AssessmentRequest) => {
    if (!USE_MOCKS) return request<AssessmentResult>("/api/assessments", { method: "POST", body: JSON.stringify(body) });
    const urgent = Object.values(body.red_flags).some(Boolean);
    return mockDelay(urgent ? mockResults[2] : mockResults[0]);
  },
  getAssessment: (ref: string) => {
    if (!USE_MOCKS) return request<AssessmentResult>(`/api/assessments/${encodeURIComponent(ref)}`);
    const found = mockFind(ref);
    return found ? mockDelay(found) : Promise.reject(apiError("Assessment not found", 404));
  },
  // Clinician view of one case (audited as view_case).
  getClinicianCase: (ref: string, clinicianKey: string) => {
    if (!USE_MOCKS) {
      return request<AssessmentResult>(`/api/clinician/assessments/${encodeURIComponent(ref)}`, { headers: { "X-Clinician-Key": clinicianKey } });
    }
    const found = mockFind(ref);
    return found ? mockDelay(found) : Promise.reject(apiError("Assessment not found", 404));
  },
  // Patient deletes one check: the ref code typed again, plus the USSD PIN for USSD checks.
  deleteAssessment: (ref: string, confirmRefCode: string, pin?: string) => {
    if (!USE_MOCKS) {
      return request<{ status: string }>(`/api/assessments/${encodeURIComponent(ref)}`, {
        method: "DELETE", body: JSON.stringify({ confirm_ref_code: confirmRefCode, ...(pin ? { pin } : {}) }),
      });
    }
    const index = mockQueue.findIndex((item) => item.ref_code === normaliseRef(ref));
    if (index === -1) return Promise.reject(apiError("Assessment not found", 404));
    if (normaliseRef(confirmRefCode) !== mockQueue[index].ref_code) return Promise.reject(apiError("Type the reference code again to confirm.", 422));
    mockQueue.splice(index, 1);
    return mockDelay({ status: "deleted" });
  },
  getQueue: (clinicianKey: string, status?: ClinicianStatus) => {
    if (USE_MOCKS) return mockDelay(status ? mockQueue.filter((item) => item.status === status) : mockQueue);
    const query = new URLSearchParams({ limit: "200", ...(status ? { status } : {}) });
    return request<AssessmentResult[]>(`/api/clinician/queue?${query}`, { headers: { "X-Clinician-Key": clinicianKey } });
  },
  updateStatus: (ref: string, status: ClinicianStatus, clinicianKey: string) => {
    if (!USE_MOCKS) {
      return request<AssessmentResult>(`/api/clinician/assessments/${encodeURIComponent(ref)}`, {
        method: "PATCH", headers: { "X-Clinician-Key": clinicianKey }, body: JSON.stringify({ status }),
      });
    }
    const found = mockFind(ref);
    if (!found) return Promise.reject(apiError("Assessment not found", 404));
    found.status = status;
    return mockDelay(found);
  },
  // Reserved channel endpoint, owned by the USSD/SMS developer.
  sendSms: (refCode: string, phone: string) =>
    USE_MOCKS
      ? Promise.reject(apiError("SMS unavailable in demo mode", 503))
      : request<{ status: string }>("/api/channels/sms/send", { method: "POST", body: JSON.stringify({ ref_code: refCode, phone }) }),
  reportUrl: (ref: string) => `${API_URL}/api/assessments/${encodeURIComponent(ref)}/report.pdf`,
  usingMocks: USE_MOCKS,
};
