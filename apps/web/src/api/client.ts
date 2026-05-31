export interface Project {
  id: number;
  year: number;
  used_threshold_rub: string;
  resident: boolean;
  created_at: string;
}

export interface Transaction {
  id: number;
  project_id: number;
  ts: string;
  type: string;
  asset: string;
  amount: string;
  rub_value: string;
  fee_rub: string;
  rate_source: string;
  external_id: string;
}

export interface YearResult {
  year: number;
  proceeds_rub: string;
  cost_rub: string;
  fees_rub: string;
  financial_result_rub: string;
  tax_base_rub: string;
  tax_rub: string;
  warnings: string[];
  calculated_at?: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, init);
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: resp.statusText }));
    const detail = err.detail;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join("; ")
          : resp.statusText;
    throw new Error(message || resp.statusText);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  listProjects: () => request<Project[]>("/projects"),
  createProject: (body: { year: number; used_threshold_rub: string; resident: boolean }) =>
    request<Project>("/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  getProject: (id: number) => request<Project>(`/projects/${id}`),
  importCsv: (id: number, exchange: string, file: File, replace = false) => {
    const form = new FormData();
    form.append("exchange", exchange);
    form.append("file", file);
    form.append("replace", replace ? "true" : "false");
    return request<{ imported: number; skipped_duplicates: number; parsed_rows?: number }>(
      `/projects/${id}/imports`,
      { method: "POST", body: form },
    );
  },
  listTransactions: (id: number) => request<Transaction[]>(`/projects/${id}/transactions`),
  calculate: (id: number) =>
    request<YearResult>(`/projects/${id}/calculate`, { method: "POST" }),
  getResult: (id: number) => request<YearResult>(`/projects/${id}/result`),
};
