import type {
  Annotation,
  AnnotationStatus,
  Box,
  Certificate,
  EffortSummary,
  ImagePage,
  AuditSummary,
  Job,
  LabelClass,
  ModelInfo,
  Project,
  ReviewItem,
  DatasetCheck,
  PointBox,
  SuggestResult,
  UploadResult,
} from "./types";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, init);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep the status text */
    }
    throw new ApiError(res.status, detail);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "content-type": "application/json" },
  body: JSON.stringify(body),
});

export const CLASS_COLORS = [
  "#e6194b",
  "#3cb44b",
  "#4363d8",
  "#f58231",
  "#911eb4",
  "#42d4f4",
  "#f032e6",
  "#bfef45",
  "#fabed4",
];

export const api = {
  listProjects: () => request<Project[]>("/projects"),
  createProject: (name: string, description = "") =>
    request<Project>("/projects", json("POST", { name, description })),
  getProject: (id: number) => request<Project>(`/projects/${id}`),
  exportPreview: (projectId: number) => request<Certificate>(`/projects/${projectId}/export/preview`),
  exportUrl: (projectId: number, query = "", format: "coco" | "yolo" | "voc" = "coco") =>
    `/api/projects/${projectId}/export/${format}${query}`,
  startAutoLabel: (projectId: number, alpha: number, reviewThreshold: number, model = "auto") =>
    request<Job>(
      `/projects/${projectId}/auto-label`,
      json("POST", { alpha, review_threshold: reviewThreshold, model }),
    ),
  latestAutoLabel: (projectId: number) => request<Job>(`/projects/${projectId}/auto-label/latest`),
  getJob: (jobId: number) => request<Job>(`/jobs/${jobId}`),
  reviewQueue: (projectId: number) => request<ReviewItem[]>(`/projects/${projectId}/review-queue`),
  auditSummary: (projectId: number) => request<AuditSummary>(`/projects/${projectId}/audit`),
  auditSample: (projectId: number, k = 30) =>
    request<Annotation[]>(`/projects/${projectId}/audit/sample?k=${k}`, { method: "POST" }),
  auditVerdict: (annotationId: number, verdict: "correct" | "incorrect") =>
    request<Annotation>(`/annotations/${annotationId}/audit`, json("POST", { verdict })),
  datasetCheck: (projectId: number) => request<DatasetCheck>(`/projects/${projectId}/dataset-check`),
  effort: (projectId: number) => request<EffortSummary>(`/projects/${projectId}/effort`),
  deleteProject: (id: number) => request<void>(`/projects/${id}`, { method: "DELETE" }),

  createClass: (projectId: number, name: string, color: string) =>
    request<LabelClass>(`/projects/${projectId}/classes`, json("POST", { name, color })),
  importModelClasses: (projectId: number) =>
    request<LabelClass[]>(`/projects/${projectId}/classes/from-model`, { method: "POST" }),
  modelInfo: () => request<ModelInfo>("/model/info"),
  suggest: (imageId: number, threshold = 0.1, model = "auto") =>
    request<SuggestResult>(`/images/${imageId}/suggest?threshold=${threshold}&model=${model}`, {
      method: "POST",
    }),
  pointBox: (imageId: number, x: number, y: number) =>
    request<PointBox>(`/images/${imageId}/point-box`, json("POST", { x, y })),
  deleteClass: (projectId: number, classId: number) =>
    request<void>(`/projects/${projectId}/classes/${classId}`, { method: "DELETE" }),

  listImages: (projectId: number, limit = 500, offset = 0) =>
    request<ImagePage>(`/projects/${projectId}/images?limit=${limit}&offset=${offset}`),
  uploadImages: (projectId: number, files: File[]) => {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    return request<UploadResult>(`/projects/${projectId}/images`, { method: "POST", body: form });
  },
  deleteImage: (id: number) => request<void>(`/images/${id}`, { method: "DELETE" }),
  imageUrl: (id: number) => `/api/images/${id}/file`,
  thumbnailUrl: (id: number) => `/api/images/${id}/thumbnail`,

  listAnnotations: (imageId: number) => request<Annotation[]>(`/images/${imageId}/annotations`),
  createAnnotation: (imageId: number, body: { class_id: number; bbox: Box }) =>
    request<Annotation>(`/images/${imageId}/annotations`, json("POST", body)),
  updateAnnotation: (
    id: number,
    body: { class_id?: number; bbox?: Box; status?: AnnotationStatus },
  ) => request<Annotation>(`/annotations/${id}`, json("PATCH", body)),
  deleteAnnotation: (id: number) => request<void>(`/annotations/${id}`, { method: "DELETE" }),
};
