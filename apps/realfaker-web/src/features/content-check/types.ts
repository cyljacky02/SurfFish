export type ContentCheckCategory =
  | 'SAFE'
  | 'NO_RISK_FOR_NOW'
  | 'POTENTIAL_SCAM'
  | 'SCAM';

export interface ContentCheckApiStartResponse {
  job_id: number;
}

export interface ContentCheckApiPollResponse {
  id: number;
  status: 0 | 1 | 2 | 3;
  category?: ContentCheckCategory;
  title?: string;
  content?: string[];
  created_at?: string;
  image_url?: string;
  urls?: Array<{ url: string; level: string }>;
  numbers?: Array<{ number: string; level: string }>;
  news?: Array<{ title: string; url: string; date: string; source: string }>;
  kindly_reminder?: string;
}

export type MessageResultKind = 'safe' | 'unknown' | 'danger';

export interface MessageResultViewModel {
  kind: MessageResultKind;
  heroTitle: string;
  heroSubtitle: string;
  cardTitle: string;
  cardDescription: string;
  bullets: string[];
  reminder?: string;
  urls?: Array<{ url: string; level: string }>;
  numbers?: Array<{ number: string; level: string }>;
  raw?: unknown;
}