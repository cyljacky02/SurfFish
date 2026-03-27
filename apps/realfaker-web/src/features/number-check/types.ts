export type NumberResultKind = 'safe' | 'danger' | 'unknown';

export interface NumberResultViewModel {
  kind: NumberResultKind;
  checkedNumber: string;
  heroTitle: string;
  heroSubtitle: string;
  cardTitle: string;
  cardDescription: string;
  notes: string[];
  raw?: unknown;
}