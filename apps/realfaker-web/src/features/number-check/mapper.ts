import type { NumberResultViewModel } from './types';

type ApiResult = {
  status: number;
  data: any;
};

export function mapNumberCheckResult(
  number: string,
  result: ApiResult
): NumberResultViewModel {
  const { status, data } = result;

  if (status === 403) {
    return {
      kind: 'unknown',
      checkedNumber: number,
      heroTitle: '授權失敗',
      heroSubtitle: 'API 金鑰缺失或無效。',
      cardTitle: '目前無法查詢這組號碼',
      cardDescription: '請確認 API 金鑰設定是否正確。',
      notes: ['請檢查 .env 檔案', '修改環境變數後請重新啟動開發伺服器'],
      raw: data,
    };
  }

  if (status === 429) {
    return {
      kind: 'unknown',
      checkedNumber: number,
      heroTitle: '請求次數過多',
      heroSubtitle: '請稍後再試一次。',
      cardTitle: '已達查詢頻率限制',
      cardDescription: '目前服務暫時收到過多請求。',
      notes: ['請稍等幾秒後再試'],
      raw: data,
    };
  }

  if (status === 504) {
    return {
      kind: 'unknown',
      checkedNumber: number,
      heroTitle: '目前無法驗證這組號碼',
      heroSubtitle: '查詢服務逾時。',
      cardTitle: '暫時無法提供可靠結果',
      cardDescription: '請稍後再試。',
      notes: ['上游回應逾時'],
      raw: data,
    };
  }

  const payload = data?.data;
  const name = payload?.name;
  const spamCategory = payload?.spam_category;
  const businessCategories = payload?.business_categories;

  if (spamCategory) {
    return {
      kind: 'danger',
      checkedNumber: number,
      heroTitle: '這組號碼可能存在問題',
      heroSubtitle: '可能與垃圾來電或詐騙活動有關。',
      cardTitle: '此號碼具有風險',
      cardDescription: `${number} \n被標記為垃圾來電類別：${spamCategory}。`,
      notes: ['請勿提供個人資料或銀行資訊'],
      raw: data,
    };
  }

  if (name) {
    return {
      kind: 'safe',
      checkedNumber: number,
      heroTitle: '這組號碼風險較低',
      heroSubtitle: '號碼屬於已知的機構或公司',
      cardTitle: '已知的企業或機構',
      cardDescription: `${number} \n屬於 ${name}。`,
      notes: businessCategories?.length
        ? [`類別：${businessCategories.join(', ')}`]
        : [],
      raw: data,
    };
  }

  return {
    kind: 'unknown',
    checkedNumber: number,
    heroTitle: '目前無法確認這組號碼',
    heroSubtitle: '資訊不足，無法判斷安全性。',
    cardTitle: '無法確認結果',
    cardDescription: `${number} \n目前沒有明確的企業或垃圾來電分類結果。`,
    notes: ['請持續保持警覺，時刻留意可能潛在的風險'],
    raw: data,
  };
}