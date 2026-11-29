export interface LabelClass {
  id: number;
  project_id: number;
  name: string;
  color: string;
  position: number;
}

export interface Project {
  id: number;
  name: string;
  description: string;
  created_at: string;
  classes: LabelClass[];
}

export interface ImageItem {
  id: number;
  project_id: number;
  filename: string;
  sha256: string;
  width: number;
  height: number;
  size_bytes: number;
  split: string | null;
  created_at: string;
}

export interface ImagePage {
  items: ImageItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

export type AnnotationStatus = "proposed" | "accepted" | "auto_accepted" | "rejected";

export interface Annotation {
  id: number;
  image_id: number;
  class_id: number;
  bbox: Box;
  polygon: number[][][] | null;
  source: "manual" | "model";
  status: AnnotationStatus;
  score: number | null;
  model_name: string | null;
  created_at: string;
  updated_at: string;
}

export interface UploadResult {
  uploaded: ImageItem[];
  skipped: { filename: string; reason: string }[];
}

export interface SuggestResult {
  model_name: string;
  created: Annotation[];
  unmapped: Record<string, number>;
}

export interface ModelEntry {
  id: "specialist" | "generalist" | "open-vocab";
  name: string;
  open_vocab: boolean;
}

export interface ModelInfo {
  loaded: boolean;
  model_name: string | null;
  class_names: string[];
  models: ModelEntry[];
}

export interface Certificate {
  images: number;
  annotations: number;
  provenance: {
    drawn_by_human: number;
    model_suggestion_reviewed_by_human: number;
    model_auto_accepted_without_review: number;
  };
  human_verified_share: number | null;
}

export interface AutoLabelResult {
  method: string;
  alpha: number;
  review_threshold: number;
  model_name: string;
  calibration: { split: string; images: number; predictions: number; correct_share: number | null };
  pool: { images: number; predictions: number };
  auto_accepted: number;
  proposed_for_review: number;
  finished_at: string;
}

export interface Job {
  id: number;
  project_id: number;
  kind: string;
  status: "queued" | "running" | "done" | "failed";
  progress: number;
  total: number;
  message: string;
  params: { alpha: number; review_threshold: number; calib_split: string } | null;
  result: AutoLabelResult | null;
  created_at: string;
  updated_at: string;
}

export interface ReviewItem {
  image_id: number;
  filename: string;
  proposed: number;
}

export interface AuditSummary {
  target_error: number | null;
  audited: number;
  incorrect: number;
  observed_error: number | null;
  ci95: [number, number] | null;
  auto_accepted_total: number;
}

export interface EffortSummary {
  boxes: number;
  counts: { drawn: number; confirmed: number; corrected: number; rejected: number; auto: number };
  seconds_per_box: Record<string, { value: number; basis: "measured" | "assumed"; n: number }>;
  manual_seconds: number;
  assisted_seconds: number;
  saved_share: number | null;
}

export interface PointBox {
  model_name: string;
  bbox: Box;
  score: number;
}

export interface DatasetCheck {
  images: number;
  boxes: number;
  per_class: { class_id: number; name: string; color: string; boxes: number }[];
  imbalance_ratio: number | null;
  tiny: { total: number; examples: { image_id: number; filename: string; annotation_id: number; width: number; height: number }[] };
  duplicates: { total: number; examples: { image_id: number; filename: string; annotation_ids: number[]; iou: number }[] };
  empty_images: { total: number; examples: { image_id: number; filename: string }[] };
  findings: string[];
}
