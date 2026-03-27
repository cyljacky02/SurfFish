const API_BASE = import.meta.env.VITE_API_BASE_URL;
const API_KEY = import.meta.env.VITE_API_KEY;

export type UrlCheckApiResult = {
  status: number;
  data: any;
  source: 'cache' | 'live';
};

async function postUrlCheck(endpoint: '/url-check' | '/url-check-cache', url: string) {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-api-key': API_KEY,
    },
    body: JSON.stringify({ url }),
  });

  const text = await response.text();

  let data: any;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  return {
    status: response.status,
    data,
  };
}

export async function checkUrlWithFallback(url: string): Promise<UrlCheckApiResult> {
  const cacheResult = await postUrlCheck('/url-check-cache', url);

  if (cacheResult.status === 200) {
    return {
      status: 200,
      data: cacheResult.data,
      source: 'cache',
    };
  }

  if (cacheResult.status === 404 || cacheResult.status === 503) {
    const liveResult = await postUrlCheck('/url-check', url);
    return {
      status: liveResult.status,
      data: liveResult.data,
      source: 'live',
    };
  }

  return {
    status: cacheResult.status,
    data: cacheResult.data,
    source: 'cache',
  };
}