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

export interface ModelInfo {
  loaded: boolean;
  model_name: string | null;
  class_names: string[];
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
