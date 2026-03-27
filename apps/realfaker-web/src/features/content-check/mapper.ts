import type {
  ContentCheckApiPollResponse,
  MessageResultViewModel,
} from './types';

export function mapContentCheckResult(
  data: ContentCheckApiPollResponse
): MessageResultViewModel {
  const category = data.category;
  const title = data.title || 'We checked this screenshot';
  const bullets = data.content || [];
  const reminder = data.kindly_reminder;

  if (category === 'SAFE' || category === 'NO_RISK_FOR_NOW') {
    return {
      kind: 'safe',
      heroTitle: 'This screenshot looks safe',
      heroSubtitle: title,
      cardTitle: 'No obvious risk detected',
      cardDescription: 'The current analysis did not find clear scam signals.',
      bullets,
      reminder,
      numbers: data.numbers,
      urls: data.urls,
      raw: data,
    };
  }

  if (category === 'POTENTIAL_SCAM' || category === 'SCAM') {
    return {
      kind: 'danger',
      heroTitle: 'Beware, this looks like a scam',
      heroSubtitle: title,
      cardTitle: 'Suspicious content detected',
      cardDescription: 'This screenshot contains signals that may indicate scam activity.',
      bullets,
      reminder,
      numbers: data.numbers,
      urls: data.urls,
      raw: data,
    };
  }

  return {
    kind: 'unknown',
    heroTitle: 'We could not fully verify this screenshot',
    heroSubtitle: title,
    cardTitle: 'Result unclear',
    cardDescription: 'The analysis result is inconclusive.',
    bullets,
    reminder,
    numbers: data.numbers,
    urls: data.urls,
    raw: data,
  };
}