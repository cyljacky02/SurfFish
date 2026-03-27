import type { UrlResultViewModel } from './types';

type ApiResult = {
  status: number;
  data: any;
};

export function mapUrlCheckResult(
  url: string,
  result: ApiResult
): UrlResultViewModel {
  const { status, data } = result;

  if (status === 400) {
    return {
      kind: 'unknown',
      checkedUrl: url,
      heroTitle: '連結格式不正確',
      heroSubtitle: '請輸入有效的網址，且需以 http:// 或 https:// 開頭。',
      cardTitle: '目前無法查詢這個連結',
      cardDescription: '網址格式不正確。',
      notes: ['請確認網址是否以 http:// 或 https:// 開頭'],
      raw: data,
    };
  }

  if (status === 403) {
    return {
      kind: 'unknown',
      checkedUrl: url,
      heroTitle: '授權失敗',
      heroSubtitle: 'API 金鑰缺失或無效。',
      cardTitle: '目前無法查詢這個連結',
      cardDescription: '請確認 API 金鑰設定是否正確。',
      notes: ['請檢查 .env.local 檔案', '修改環境變數後請重新啟動開發伺服器'],
      raw: data,
    };
  }

  if (status === 404) {
    return {
      kind: 'unknown',
      checkedUrl: url,
      heroTitle: '目前無法驗證這個連結',
      heroSubtitle: '目前尚無可用的分析資料。',
      cardTitle: '查無相關資料',
      cardDescription: '連結依舊可能存在風險',
      notes: ['請提高警覺', '可稍後再重新查詢一次'],
      raw: data,
    };
  }

  if (status === 429) {
    return {
      kind: 'unknown',
      checkedUrl: url,
      heroTitle: '請求次數過多',
      heroSubtitle: '請稍後再試一次。',
      cardTitle: '已達查詢頻率限制',
      cardDescription: '目前服務收到過多請求。',
      notes: ['請幾秒後再重試'],
      raw: data,
    };
  }

  if (status === 502 || status === 503 || status === 504) {
    return {
      kind: 'unknown',
      checkedUrl: url,
      heroTitle: '目前無法驗證這個連結',
      heroSubtitle: '查詢服務暫時無法使用，或分析資料已過期。',
      cardTitle: '暫時無法提供可靠結果',
      cardDescription: '請稍後再試。',
      notes: ['上游服務可能暫時異常'],
      raw: data,
    };
  }

  const score = data?.score;
  const blacklisted = data?.blacklisted;
  const isOffline = data?.is_offline;
  const scoreStatus = data?.score_status;

  if (blacklisted === true) {
    return {
      kind: 'danger',
      checkedUrl: url,
      heroTitle: '這個連結可能存在風險',
      heroSubtitle: '請不要點擊此連結，也不要輸入任何個人資訊。',
      cardTitle: '此連結具有風險',
      cardDescription: `${url}\n已被標記於封鎖或風險名單中。`,
      notes: ['此連結已被標示為不安全'],
      raw: data,
    };
  }

  if (isOffline === true || scoreStatus === 'outdated' || score == null) {
    return {
      kind: 'danger',
      checkedUrl: url,
      heroTitle: '這個連結看起來很可疑',
      heroSubtitle: '此連結可能不安全，或網站目前無法使用。請勿輸入敏感資訊。',
      cardTitle: '此連結可能具有風險',
      cardDescription: `${url}\n目前無法正常存取，或分析資料已過期。`,
      notes: ['網站可能已離線', '可能不是最新的分析資料'],
      raw: data,
    };
  }

  if (
    typeof score === 'number' &&
    score >= 95 &&
    blacklisted === false &&
    isOffline === false &&
    scoreStatus === 'up_to_date'
  ) {
    return {
      kind: 'safe',
      checkedUrl: url,
      heroTitle: '這個連結風險較低',
      heroSubtitle: '這個網站很可能是安全網站。',
      cardTitle: '此連結看起來可信',
      cardDescription: `${url}\n具有一定的可信度。`,
      notes: [`分數：${score}`],
      raw: data,
    };
  }

  if (typeof score === 'number' && score < 80) {
    return {
      kind: 'danger',
      checkedUrl: url,
      heroTitle: '這個連結可能存在風險',
      heroSubtitle: '此網站的可信分數偏低，請務必小心。',
      cardTitle: '此連結具有風險',
      cardDescription: `${url}\n可信分數偏低。`,
      notes: [`分數：${score}`],
      raw: data,
    };
  }

  if (typeof score === 'number' && score >= 80) {
    return {
      kind: 'unknown',
      checkedUrl: url,
      heroTitle: '這個連結可能是正常的',
      heroSubtitle: '可信分數相對較高，但目前仍無法完全確認。',
      cardTitle: '結果仍需進一步留意',
      cardDescription: `${url}\n可信分數中高，但仍建議你仔細再次確認。`,
      notes: [`分數：${score}`, '請再次確認網域名稱是否正確'],
      raw: data,
    };
  }

  return {
    kind: 'unknown',
    checkedUrl: url,
    heroTitle: '目前無法確認這個連結',
    heroSubtitle: '目前資訊不足，無法做出明確判斷。',
    cardTitle: '無法確認結果',
    cardDescription: `${url}\n目前沒有足夠資料可供判斷。`,
    notes: ['請持續保持警覺，避免點擊可疑連結'],
    raw: data,
  };
}