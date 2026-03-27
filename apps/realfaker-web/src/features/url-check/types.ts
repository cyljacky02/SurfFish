export type UrlResultKind = 'safe' | 'unknown' | 'danger';

export interface UrlResultViewModel {
    kind: UrlResultKind;
    checkedUrl: string;
    heroTitle: string;
    heroSubtitle: string;
    cardTitle: string;
    cardDescription: string;
    notes: string[];
    raw?: unknown;
}